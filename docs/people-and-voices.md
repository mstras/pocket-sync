# People and voice recognition

Name a speaker once and Pocket Library recognises them in later recordings by their voice. For speakers it doesn't recognise, the AI works out names from the conversation, using the people you know as hints.

## How it works

1. **You name someone.** On a recording's Transcript tab, type a name on a speaker chip. It suggests people you already know. That person is added to your People list and, if the recording has audio, Pocket Library saves a **voiceprint**: a short numeric fingerprint of how they sound.
2. **A new recording arrives.** Each speaker is compared with the voices you know. A match is named straight away, and nobody has to say the name.
3. **The AI fills in the rest** from the conversation (introductions, people addressing each other), using your People list and notes as hints.
4. **You stay in charge.** Names you type are never changed by voice matching or the AI.

This runs automatically on new recordings when **Name speakers automatically** is on (Settings → Summaries; on by default). On any recording, **Identify speakers** runs it by hand.

## Speaker chips

Each speaker chip at the top of the transcript shows how the name was given:

| Badge | Meaning |
|---|---|
| *(none)* | You typed it |
| **VOICE 92%** | Recognised by voice; the number is how similar it sounded |
| **AI** | Worked out from the conversation |

To correct a name, type the right one. That fixes this recording and teaches the voice for next time. Clearing a name you typed also forgets the voiceprint learned from that recording.

Names are used everywhere: the transcript, search, the speaker filter, summaries written afterwards, exports, share links and the Claude connector.

## Settings → People & voices

Lists everyone you've named, with how many recordings their voice was learned from and when they were last heard.

- **Add a person:** type a name (and optionally a note) at the bottom and tap **Add**, to add someone before they've spoken.
- **Note:** a hint for the AI, such as "coworker", "client at Acme" or "my sister". Notes help the AI pick the right person when it's working from the conversation.
- **Rename:** edit the name and tap away. Renaming onto a name that already exists **merges** the two.
- **Forget voice:** removes their voiceprints but keeps the person. Tap twice to confirm.
- **Remove:** deletes the person and their voiceprints. Names already on recordings stay. Tap twice to confirm.
- **Learn voices from speakers I've already named:** goes through your existing recordings once and learns a voice for every speaker you've named. Useful right after upgrading.
- **Recognise people by voice in new recordings:** turn voice recognition off just for you. The AI step still runs.

People and voiceprints are private to each user.

## Accuracy

- It works best with at least a few seconds of clear speech from a person, and improves as it hears them in more recordings. It keeps up to 12 samples per person.
- Speakerphones, crosstalk, background noise and very short turns are harder.
- A match needs 65% similarity and must clearly beat the next-closest person. If you see wrong matches, raise `VOICE_THRESHOLD` (for example `0.7`). If it misses people it should know, lower it a little (for example `0.6`).
- Pocket's speaker separation decides who "Speaker 1" and "Speaker 2" are. If Pocket merges two people into one speaker, voice matching can't split them.

## Privacy and resources

- Voiceprints are made by a small speaker-recognition model (CAM++, about 30 MB, built into the image) running on your server's CPU through sherpa-onnx. **No audio or voiceprint is sent anywhere.**
- A few seconds of CPU per recording; no GPU needed.
- Voiceprints are numbers, not audio; they can't be played back.
- Deleting a person deletes their voiceprints. Deleting a recording for good deletes the voiceprints learned from it.
- An admin can turn voice recognition off for everyone with `VOICE_ID=false`.
- Voiceprints are stored in `state.db`. Speaker names for each recording are in its `speakers.json`.
