# <img src='icon.png' card_color='#000000' width='50' height='50' style='vertical-align:bottom'/> OpenVoiceOS for Home Assistant

One Home Assistant integration for any OpenVoiceOS: each OVOS shows up in Home
Assistant as a device you can see, set and automate. Made for
[Emkay](https://emkay.ai), works on any OpenVoiceOS – ovos-installer,
raspOVOS, a Mark II, an OVOS in a VM.

## What you get

*"Turn off listening in the bedroom at night"* – an automation with one switch.
Each OVOS is a **device**, with what can be seen and set on it as entities:
volume, listening on/off, its state, the last question and answer, and its own
sensors. Automations can make it say something or ask it something. It all
comes from the OVOS bus, which every OVOS speaks, so it is the same whatever
kind of OVOS it is.

- **The control panel** – with [ovos-control-panel](https://github.com/OpenVoiceOS/ovos-control-panel)
  on the device, Home Assistant also gets what the panel can set: language,
  units, voice, speech to text, wake word, skills on and off, **each skill's
  settings**, the release channel – and its health, updates, restart, reboot
  and **backups** kept in Home Assistant.
- **The network log** – what the device sent out of the house, and to whom,
  as an event and sensors.
- **The Assist button can be Emkay** – choose your OpenVoiceOS as the one who
  answers in Home Assistant's Assist, and ask its skills from the button, the
  app on your phone and Home Assistant's own Voice speakers
  ([how](#emkay-in-assist)).
- **Assist satellites** – devices that send audio, like Emkay, are ordinary
  Assist devices: pick their pipeline in Home Assistant, announce on them,
  start a conversation, set timers.
- **A house with satellites** – a HiveMind hub ([Emkay Home](https://github.com/emkay-voice/emkay-home)
  or any hivemind-core) brings each satellite along as a device of its own,
  *connected via* the hub: the kitchen tablet, the bedroom phone, a Pi.

The device connects **to** Home Assistant, so it works for a browser and
behind NAT, and no port is opened on the device. Home Assistant connecting to
an OVOS over HiveMind itself is [#8](https://github.com/emkay-voice/ha-ovos-integration/issues/8).

## Install

With [HACS](https://hacs.xyz): *HACS → ⋮ → Custom repositories*, add
`https://github.com/emkay-voice/ha-ovos-integration` as an **Integration**,
then download **OpenVoiceOS** and restart Home Assistant.

Or by hand: copy `custom_components/ovos` into your Home Assistant's
`config/custom_components/` and restart.

## Connect a device

1. Add the **OpenVoiceOS** integration (*Settings → Devices & services → Add
   integration*). This lets devices connect to this Home Assistant.
2. Point the device at Home Assistant and log in:
   - **Emkay**: ⚙ → *Where should Emkay think?* → *Connect to my Home Assistant*
     (with Emkay thinking on the device), or Home Assistant as the brain (an
     Assist satellite).
   - **Emkay Home**: the **Home Assistant** card on the house page. Its Emkays
     come along by themselves.
   - **Any other OVOS**: [ovos-phal-plugin-ha-link](https://github.com/emkay-voice/ovos-phal-plugin-ha-link),
     a PHAL plugin, with Home Assistant's address and a long-lived token in
     `mycroft.conf`. With [ovos-assist-pipeline-plugin](https://github.com/emkay-voice/ovos-assist-pipeline-plugin)
     next to it, what Assist knows (*"turn off the light on the stairs"*) goes
     to Home Assistant.
3. The device appears under *Settings → Devices & services → Discovered*. Add it.

## Emkay in Assist

Assist – the button at the top of Home Assistant – is answered by the
*assistant* you have chosen, and each has a *conversation agent*. Every
OpenVoiceOS that is connected and thinks for itself is one: Emkay Home, a Mark
II, an Emkay with the brain on the device.

1. *Settings → Voice assistants → Add assistant*. Call it Emkay.
2. Under **Conversation agent**, choose your OpenVoiceOS – **Emkay Home**, for the house.
3. Choose speech-to-text and text-to-speech as for any assistant.
4. Pick it in Assist's window. To have it answer everywhere, make it the
   preferred one: *⋮ → Set as preferred*.

It is a choice: nothing changes until you make it, and Home Assistant's own
assistant is still there beside it. The house answers Assist without saying it
out loud at home, and when a skill asks back (*"which list?"*) you can answer.
Assist shows text and speaks; Emkay's face and what a skill shows on the screen
don't come along.

*"Turn off the light"* still works: OpenVoiceOS asks Home Assistant's own agent
about the home ([ovos-assist-pipeline-plugin](https://github.com/emkay-voice/ovos-assist-pipeline-plugin);
Emkay Home has it from the start).

## More

- [docs/devices.md](docs/devices.md) – the entities and actions, and the bus messages behind them
- [docs/protocol.md](docs/protocol.md) – the protocol, for anyone writing a client
  ([`tools/ovos_ha_bridge.py`](tools/ovos_ha_bridge.py) is a small reference client)

## Coming from 0.8.0

Up to 0.8.0 the integration could also manage the
[haos-ovos-addons](https://github.com/andlo/haos-ovos-addons) (their shared
config, skills and persona). That part is gone from 0.9.0, so the integration
is only about OpenVoiceOS devices. An old *OpenVoiceOS add-ons* entry now fails
to load: delete it. [v0.8.0](https://github.com/emkay-voice/ha-ovos-integration/releases/tag/v0.8.0)
is the last version with it.

## Thanks

- The idea of a browser as an Assist satellite over Home Assistant's WebSocket
  API comes from [Voice Satellite](https://github.com/jxlarrea/voice-satellite-card-integration) by jxlarrea.

## Questions and ideas

Ask, share an idea or show what you made in [Emkay's discussions](https://github.com/orgs/emkay-voice/discussions) – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ha-ovos-integration/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.

The OpenVoiceOS logo belongs to the [OpenVoiceOS project](https://openvoiceos.org)
and is shown only to say what the integration works with; this project is not
made or endorsed by OpenVoiceOS.
