"""An OpenVoiceOS as the agent of an assistant, in a real Home Assistant (issue #25).

    pip install pytest-homeassistant-custom-component && pytest tests/ha

The device is a WebSocket client of our own, as ovos-phal-plugin-ha-link is.
"""
import asyncio

import pytest
from homeassistant.components import conversation
from homeassistant.core import Context
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ovos.device import conversation as agent

DEVICE = "ovos-kitchen-1"
AGENT = "conversation.kitchen"


@pytest.fixture(autouse=True)
def impatient(monkeypatch):
    monkeypatch.setattr(agent, "ANSWER_TIMEOUT", 1)
    monkeypatch.setattr(agent, "QUIET", 0.1)


class Device:
    """An OVOS on the other end: `replies` says what it does with a sentence."""

    def __init__(self, ws, replies):
        self.ws, self.replies, self.asked, self.n = ws, replies, [], 10

    async def bus(self, msg_type, data, context):
        self.n += 1
        await self.ws.send_json({"id": self.n, "type": "ovos/bus", "device_id": DEVICE,
                                 "message": {"type": msg_type, "data": data, "context": context}})

    async def run(self):
        while True:
            msg = await self.ws.receive_json()
            message = (msg.get("event") or {}).get("message")
            if not message:
                continue
            if message["type"] == "mycroft.skills.is_ready":
                await self.bus("mycroft.skills.is_ready.response", {"status": True}, {})
            if message["type"] == "recognizer_loop:utterance":
                self.asked.append(message)
                await self.replies(self, message)


async def connect(hass, hass_ws_client, hass_admin_user, replies, **info):
    assert await async_setup_component(hass, "homeassistant", {})
    MockConfigEntry(domain="ovos", version=2, data={"entry_type": "inbound"}, unique_id="inbound").add_to_hass(hass)
    via = info.pop("via", None)
    MockConfigEntry(domain="ovos", version=2, title="Kitchen", unique_id=DEVICE, data={
        "entry_type": "device", "device_id": DEVICE, "name": "Kitchen", "user_id": hass_admin_user.id,
        "transport": "inbound", **({"via_device": via} if via else {})}).add_to_hass(hass)
    assert await async_setup_component(hass, "ovos", {})
    await hass.async_block_till_done()
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "ovos/connect", "protocol": 1, "device_id": DEVICE, "name": "Kitchen",
                        "lang": "da-DK", **info})
    device = Device(ws, replies)
    task = hass.async_create_background_task(device.run(), "device")
    for _ in range(50):
        await asyncio.sleep(0.01)
        if hass.states.get(AGENT):
            break
    return device, task


async def ask(hass, text, conversation_id=None, language="da"):
    return await conversation.async_converse(hass, text, conversation_id, Context(), language=language, agent_id=AGENT)


def said(result):
    return result.response.speech["plain"]["speech"]


async def test_asked_in_assist_the_device_answers(hass, hass_ws_client, hass_admin_user):
    async def replies(device, message):
        context = {**message["context"], "source": "skills", "destination": "homeassistant"}
        await device.bus("ovos.utterance.speak", {"utterance": "Klokken er ti"}, context)
        await device.bus("speak", {"utterance": "Klokken er ti"}, context)       # the same, under its old name
        await device.bus("speak", {"utterance": "Og det er tirsdag"}, context)
        await device.bus("ovos.utterance.handled", {}, context)

    device, task = await connect(hass, hass_ws_client, hass_admin_user, replies)
    result = await ask(hass, "hvad er klokken")
    assert said(result) == "Klokken er ti\nOg det er tirsdag" and not result.continue_conversation
    asked = device.asked[0]
    assert asked["data"] == {"utterances": ["hvad er klokken"], "lang": "da-DK"}
    # a session of its own: OVOS says out loud only what is in the device's own, "default"
    assert asked["context"]["session"]["session_id"].startswith("ha-assist-")
    assert asked["context"]["source"] == "homeassistant" and asked["context"]["destination"] == ["skills"]
    # and it isn't shown as what the device was asked
    assert hass.states.get("sensor.kitchen_last_answer").state == "unknown"
    task.cancel()


async def test_a_skill_asks_back(hass, hass_ws_client, hass_admin_user):
    async def replies(device, message):
        context = message["context"]
        if len(device.asked) == 1:
            # it waits for the answer: this one isn't done yet
            session = {**context["session"], "response_mode": {"skill_id": "ovos-skill-lists"}}
            await device.bus("speak", {"utterance": "Hvilken liste?", "expect_response": True}, {"session": session})
        else:
            await device.bus("ovos.utterance.handled", {}, context)              # the answer was taken
            await device.bus("speak", {"utterance": "Brød er på indkøbslisten"}, context)
            await device.bus("ovos.utterance.handled", {}, context)              # and now the first is done

    device, task = await connect(hass, hass_ws_client, hass_admin_user, replies)
    first = await ask(hass, "sæt brød på listen")
    assert said(first) == "Hvilken liste?" and first.continue_conversation
    second = await ask(hass, "indkøbslisten", first.conversation_id)
    assert said(second) == "Brød er på indkøbslisten" and not second.continue_conversation
    one, two = (m["context"]["session"] for m in device.asked)
    assert one["session_id"] == two["session_id"] and two["response_mode"] == {"skill_id": "ovos-skill-lists"}
    task.cancel()


async def test_two_at_once_each_get_their_own(hass, hass_ws_client, hass_admin_user):
    waiting = []

    async def replies(device, message):
        waiting.append(message)
        if len(waiting) == 2:
            for m in reversed(waiting):
                await device.bus("speak", {"utterance": f"svar på {m['data']['utterances'][0]}"}, m["context"])
                await device.bus("ovos.utterance.handled", {}, m["context"])

    _, task = await connect(hass, hass_ws_client, hass_admin_user, replies)
    one, two = await asyncio.gather(ask(hass, "et"), ask(hass, "to"))
    assert (said(one), said(two)) == ("svar på et", "svar på to")
    task.cancel()


async def test_no_answer_is_said_in_a_sentence(hass, hass_ws_client, hass_admin_user):
    async def replies(device, message):
        pass

    device, task = await connect(hass, hass_ws_client, hass_admin_user, replies)
    assert said(await ask(hass, "hallo")) == "Kitchen svarede ikke."
    task.cancel()
    await device.ws.close()
    for _ in range(50):
        await asyncio.sleep(0.01)
        if hass.states.get(AGENT).state == "unavailable":
            break
    assert said(await ask(hass, "hallo")) == "Kitchen er ikke forbundet til Home Assistant lige nu."


async def test_what_the_device_says_itself_is_not_assists(hass, hass_ws_client, hass_admin_user):
    async def replies(device, message):
        await device.bus("speak", {"utterance": "Din pizza er færdig"}, {"session": {"session_id": "default"}})
        await device.bus("speak", {"utterance": "Fem grader"}, message["context"])
        await device.bus("ovos.utterance.handled", {}, message["context"])

    _, task = await connect(hass, hass_ws_client, hass_admin_user, replies)
    assert said(await ask(hass, "hvor koldt er det")) == "Fem grader"
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kitchen_last_answer").state == "Din pizza er færdig"
    task.cancel()


async def test_a_satellite_of_a_house_is_no_agent(hass, hass_ws_client, hass_admin_user):
    async def replies(device, message):
        pass

    MockConfigEntry(domain="ovos", version=2, title="House", unique_id="ovos-the-house", data={
        "entry_type": "device", "device_id": "ovos-the-house", "name": "House", "user_id": hass_admin_user.id,
        "transport": "inbound"}).add_to_hass(hass)
    _, task = await connect(hass, hass_ws_client, hass_admin_user, replies, via="ovos-the-house")
    assert not [s for s in hass.states.async_entity_ids("conversation") if "kitchen" in s]
    task.cancel()
