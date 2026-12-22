"""An OpenVoiceOS as the one who answers in Home Assistant's Assist (issue #25).

Each OVOS that thinks for itself is a conversation agent, which can be chosen
in an assistant (Settings -> Voice assistants). What is asked there is asked of
the device, and what its skills say comes back as the answer.

The question goes over the bus as if it was said to the device, but in a
session of its own. That is what keeps it apart: OVOS says out loud only what
belongs to the device's own session ("default"), so the answer comes here and
isn't said in the room, and two who ask at once each get their own. The session
is OVOS' memory of the conversation -- which skill is asking something back --
and it is the asker's to keep, so the last one seen is sent with the next
question.

An answer is over when OVOS says it is done with the question
(ovos.utterance.handled), or when a skill asks something back: then it waits
for the next sentence, and the first one isn't done before that.
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict
import logging
from typing import Any

from homeassistant.components.conversation import (
    AssistantContent,
    ChatLog,
    ConversationEntity,
    ConversationInput,
    ConversationResult,
)
from homeassistant.const import MATCH_ALL
from homeassistant.core import callback
from homeassistant.helpers import intent
from homeassistant.helpers.translation import async_get_translations

from ..const import CONF_VIA_DEVICE, DOMAIN
from .bus import CAP_BRAIN, SESSION_PREFIX, OvosDevice
from .entity import OvosDeviceEntity, setup_capabilities

_LOGGER = logging.getLogger(__name__)

# How long an answer may take in all, and how long after OVOS is done, or after
# something was said, more may still come
ANSWER_TIMEOUT = 30
QUIET = 1.5
# Conversations whose session is remembered
KEEP = 50


async def async_setup_entry(hass, entry, add_entities):
    def factory(device: OvosDevice, cap: str) -> list:
        # a satellite of a hub thinks with the hub, which is an agent itself
        if cap != CAP_BRAIN or entry.data.get(CONF_VIA_DEVICE):
            return []
        return [OvosAgent(device)]

    setup_capabilities(hass, entry, add_entities, factory)


class Conversation:
    """One conversation with the device: its session, and what is said in it."""

    def __init__(self, session_id: str) -> None:
        self.session: dict[str, Any] = {"session_id": session_id}
        self.said: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        self.open = 0       # questions OVOS isn't done with

    @callback
    def message(self, msg_type: str, message: dict[str, Any]) -> None:
        session = (message.get("context") or {}).get("session")
        if isinstance(session, dict):
            self.session = session
        if msg_type == "speak":
            self.said.put_nowait(message.get("data") or {})
        elif msg_type == "ovos.utterance.handled":
            self.open = max(0, self.open - 1)
            self.said.put_nowait(None)

    async def answer(self) -> tuple[list[str], bool]:
        """What was said, and whether it was a question back."""
        lines: list[str] = []
        done = False
        end = asyncio.get_running_loop().time() + ANSWER_TIMEOUT
        while (left := end - asyncio.get_running_loop().time()) > 0:
            # done with all of it – or with this one, and it has been answered: an earlier
            # question that OVOS never got done with is not waited for
            settled = self.open == 0 or (done and bool(lines))
            try:
                data = await asyncio.wait_for(self.said.get(), min(left, QUIET) if settled else left)
            except TimeoutError:
                break
            if data is None:
                done = True
                if self.open == 0 and lines:
                    break
                continue
            if text := str(data.get("utterance") or "").strip():
                lines.append(text)
            if data.get("expect_response"):
                return lines, True
        return lines, False


class OvosAgent(OvosDeviceEntity, ConversationEntity):
    # the device's own name: that is who one chooses in an assistant
    _attr_name = None

    def __init__(self, device: OvosDevice) -> None:
        super().__init__(device, "assist")
        self._conversations: OrderedDict[str, Conversation] = OrderedDict()

    @property
    def supported_languages(self) -> str:
        return MATCH_ALL

    @property
    def available(self) -> bool:
        # with Home Assistant as its brain, asking it would be asking ourselves
        return super().available and not self.device.info.get("satellite")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.device.conversation = self._message
        self.async_on_remove(self._gone)

    @callback
    def _gone(self) -> None:
        self.device.conversation = None

    @callback
    def _message(self, session_id: str, msg_type: str, message: dict[str, Any]) -> None:
        if (conversation := self._conversations.get(session_id)) is not None:
            conversation.message(msg_type, message)

    def _lang(self, language: str) -> str:
        """Home Assistant says da, OVOS da-DK: the device's own, when it is the same language."""
        own = str(self.device.info.get("lang") or "")
        return own if own.split("-")[0].lower() == language.split("-")[0].lower() else language

    async def _async_handle_message(self, user_input: ConversationInput, chat_log: ChatLog) -> ConversationResult:
        session_id = f"{SESSION_PREFIX}{chat_log.conversation_id}"
        conversation = self._conversations.setdefault(session_id, Conversation(session_id))
        self._conversations.move_to_end(session_id)
        while len(self._conversations) > KEEP:
            self._conversations.popitem(last=False)
        while not conversation.said.empty():    # something said after the last answer was given
            conversation.said.get_nowait()

        lang = self._lang(user_input.language)
        lines: list[str] = []
        asks = False
        conversation.open += 1
        if self.available and self.device.send(
            "recognizer_loop:utterance", {"utterances": [user_input.text], "lang": lang},
            # who asks: OVOS turns the two around for the answer
            {"destination": ["skills"], "session": {**conversation.session, "lang": lang}},
        ):
            lines, asks = await conversation.answer()

        response = intent.IntentResponse(language=user_input.language)
        if lines:
            text = "\n".join(lines)
            response.async_set_speech(text)
        else:
            conversation.open = 0
            key = "no_answer" if self.available else "not_connected"
            text = await self._text(key, user_input.language)
            response.async_set_error(intent.IntentResponseErrorCode.FAILED_TO_HANDLE, text)
        chat_log.async_add_assistant_content_without_tools(
            AssistantContent(agent_id=user_input.agent_id, content=text))
        return ConversationResult(response=response, conversation_id=chat_log.conversation_id,
                                  continue_conversation=asks)

    async def _text(self, key: str, language: str) -> str:
        texts = await async_get_translations(self.hass, language, "exceptions", {DOMAIN})
        text = texts.get(f"component.{DOMAIN}.exceptions.{key}.message", key)
        return text.replace("{name}", self.device.entry.title)
