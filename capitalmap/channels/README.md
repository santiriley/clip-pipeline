# Channels

One pipeline, several accounts. Capital Map is the default: with no channel named, every command runs exactly as
before. Another account is a file here, `channels/<id>.yaml`, laid over `config.yaml` key by key. Run it with
`CAPMAP_CHANNEL=<id>` in the environment, or `python -m capmap --channel <id> <command>`.

What a channel file changes, and what it can't touch:

- **Its own data.** Drafts, ledger and the covered list live in `data/<id>/` unless the file sets `work_dir`.
- **Its own accounts.** Postiz ids come from `POSTIZ_<ID>_<PLATFORM>_ID` (for `es-world`:
  `POSTIZ_ES_WORLD_INSTAGRAM_ID`), or from `channel.env_prefix` if the file sets one. Ids it doesn't set are cleared,
  so a missing id skips that platform. It can never post to Capital Map's accounts by accident.
- **Its language.** `channel.language: es` adds the Spanish rules in `capmap/lang.py` to the writer's prompt.
- **Its sources.** `sources_file: sources.es.yaml` swaps the feed list.
- Anything else in `config.yaml` (voice, slots, `crew`, `gate`) can be overridden the same way.

The crew follows the channel's language where it matters today: the check before posting (`crew/gate.py`) hears the
voice with a multilingual Whisper model and the channel's language. The reviewer's and the vision check's prompts
still describe Capital Map's deal videos; a channel with another format needs its own versions of those first.

Example:

```yaml
channel:
  name: Working name, set when the accounts exist
  language: es
sources_file: sources.es.yaml
voice:
  voice_id: ""        # chosen from three Spanish samples before launch
gate:
  mode: report        # hold nothing while the new format is calibrated
posting:
  timezone: America/Costa_Rica
```
