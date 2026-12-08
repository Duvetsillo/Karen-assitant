# Conversational memory repair — 2026-12-08

## Confirmed diagnosis

The failing WhatsApp turn used `agent:main:main`, session
`ac754ab1-7957-4750-b22c-dc8f452752e7`. Events 118–119 show a direct
`memory_search` call followed by `Tool memory_search not found`.
The gateway journal at 17:23:37 -04:00 confirms four tools were cataloged
behind the compact Tool Search surface. In the installed 2026.9.5 runtime,
hidden names are resolved directly only in directory mode. The model called
the native name instead of the compact catalog control. Administrative tool
invocation used a different tool surface and therefore succeeded.

`tools.toolSearch=false` was already applied before this work, with journaled
reload at 17:37:49. `agents.defaults.experimental.localModelLean=false` was
also already present. Lean mode's deny set does not include memory tools.
No identity was falsified: the genuine WhatsApp sender remains
`senderIsOwner=false`; this property does not itself forbid allowed memory tools.

A real gateway conversation, run `09b37b67-a78a-43b6-b812-88ace1f0af71`,
used the existing session and executed `memory_search` successfully, with one
tool call and no failures. Events 125–128 contain the actual search and response:
5.569 seconds, Qwen3.5 2B, `memory/2026-12-08-inference-optimization.md`.
Elapsed time was 234.964 s. No index rebuild was needed.

## Installed change

`runtime/deploy/server/karen-pre-recall.mjs` extends the existing memory-core
`before_prompt_build` hook. Its tool factory retains the native, session-scoped
memory tool; retrieval requires current hook authority and matching native
session, sender, channel and account. Prompt metadata never grants authority.

Automatic recall permits authenticated administrative CLI/webchat owners, or
explicitly allowlisted WhatsApp senders under the current direct-only policy.
Sandboxed, group, other-account, other-session and unidentified callers are
excluded. Live configuration is checked again before retrieval. Schedules and
non-user triggers do not invoke this hook.

The hook uses native `currentUserMessage`, deterministic intent/keyword
selection, the existing local index and `corpus=memory`. It makes no model call,
creates no database and changes no tool permissions. It retrieves at most three
650-character excerpts, includes file/line sources, marks excerpts as data,
and distinguishes empty results from technical failure. Deadline: four seconds.
No Dreaming candidate is promoted or written to permanent memory.

`install_memory_recall.py` checks a unique upstream anchor and JavaScript syntax,
backs up the exact files, and patches only the native search registration.
It accepts the already patched entry for helper updates. A future OpenClaw
upgrade may replace this patch; rerun the installer in preview mode and verify
the anchor and acceptance tests before applying it again.

Deployment commands, inside CT101:

```sh
python3 /tmp/install_memory_recall.py --entry /opt/karen-openclaw-patched/node_modules/openclaw/dist/extensions/memory-core/index.js
python3 /tmp/install_memory_recall.py --entry /opt/karen-openclaw-patched/node_modules/openclaw/dist/extensions/memory-core/index.js --apply
systemctl restart karen-assistant
```

Configuration validated with `openclaw config validate` before installation.
Only the gateway was restarted, while idle. Ollama, proxy, Neural, NoteGuardian
and Syncthing were preserved. Existing summary schedules were not modified.

## Evidence and limits

- `node --test runtime/qa/test_memory_recall.mjs`: five tests pass, including
  authorization, account/session isolation, live revocation, bounded sources,
  greetings, malformed results and empty/error distinction.
- Gateway run `0e12b2f5-9ebd-4438-827a-61b7f53ea7af`: automatic retrieval
  `status=ok hits=3 ms=451`, followed by the correct sourced answer with no
  model-selected tool call. Total 151.564 s, 5656 input tokens, 90 output tokens.
  This used a separate short QA session, so it is not a controlled speedup
  comparison against the 234.964 s historical session.
- After helper update and gateway restart, a genuine user-sent WhatsApp turn
  arrived at 18:41:33 -04:00 with `senderIsOwner=false`. Automatic retrieval
  for run `90a57571-4b69-4e90-bbe4-b37f8c1bf1a2` succeeded in 558 ms,
  with three hits. Event 130 answered correctly with 5.569 seconds, Qwen3.5 2B
  and the exact source file. The channel sent the response in 291 ms;
  total WhatsApp hot-path time was 215.967 s. No direct memory tool call was
  requested by the model during this turn; retrieval preceded inference.
- Native administrative searches independently retrieved four inference threads
  from `MEMORY.md#L28-L29` in 15 ms, and zero hits for the synthetic key
  `zxqv991extraterrestre` in 6 ms.
- After the final helper update and gateway restart, conversational run
  `18f2b2bd-2e99-47ea-beaa-2134d2175602` automatically retrieved memory in
  389 ms and answered four inference threads with `MEMORY.md` as source.
  Gateway duration: 47.009 s. Run `d4023f49-1b2b-4eba-b9dc-6835ab6242d4`
  returned no facts about the nonexistent key; automatic recall explicitly
  logged `status=empty hits=0 ms=6`. Duration: 31.554 s. Its wording still
  generalized the scope of the search to prior context; improve that phrasing
  separately rather than treating it as a certified exhaustive search.
- Greeting run `f95c3606-2762-441a-ae3e-dfc7d29c834c` completed in 122 ms
  inside the gateway (1.146 s including CLI startup), with zero input and
  output model tokens and no memory retrieval.
- Six services remain active; WhatsApp reports linked/running/connected and
  no last error. Cron schedules remain enabled at 07:00, 13:00, 15:00 and 23:30
  America/Santo_Domingo; the separate existing 03:00 task was also preserved.
- A standalone synthetic WhatsApp-envelope replay was rejected by native
  transcript writer ownership checks. No ownership check was bypassed. The
  unsupported diagnostic was discarded; acceptance uses the gateway and actual
  received WhatsApp message instead.

Backups: `/var/backups/karen/memory-recall-20261208T223649Z` (original entry)
and `/var/backups/karen/memory-recall-20261208T224016Z` and
`/var/backups/karen/memory-recall-20261208T224539Z` (subsequent helper updates).
Rollback: restore the first backup's `index.js`, remove only
`dist/extensions/memory-core/karen-pre-recall.mjs`, validate syntax, and restart
the idle gateway. Retain `tools.toolSearch=false` to preserve direct tool calls.

## Remaining work

P2 remains open: normal full-context prompts still contain several thousand
tokens. A sub-second search does not imply a sub-30-second response. No safety
instructions, tool continuations, history or permissions were trimmed.

The deployed Obsidian branch still tests the final user message, which can be
the internal context trailer. The router already has strict
`internal_context_text(payload)` extraction; reuse it in a separately tested
vault change. The manually optimized deployed proxy/router differ from the
older repository versions; preserve those changes before any future deployment.

P3/P4 remain open: consolidation previews, local embeddings evaluation, full
9B/tool validation and integration regressions. No model download, GPU use,
candidate promotion, history deletion or infrastructure change occurred.
