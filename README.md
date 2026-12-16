# Lectio

Lectio turns a student's notes and past graded tests into audio lessons that sound like a lesson rather
than a podcast. One teacher voice explains the topic in blocks of four to six minutes, stops after each block
to ask a question, waits for a written answer and corrects it, and closes with a mock oral exam in the style
of that specific teacher. Before preparing a lesson the student picks the kind (full explanation, quick review
with many questions, or a mock oral exam only), which notes and tests to use (the server suggests the ones that
match the topic), and can add free-form instructions such as "focus on dates and names".

The calibration comes from the tests themselves. The student photographs a graded test, asks Gemini to
transcribe it with a fixed template (question, own answer, the teacher's corrections, points), and drops the
file into the subject. The server reads every test of that subject and keeps a "teacher profile": recurring
topics, types of question, what gets marked down and what gets rewarded. Every lesson of that subject is
written against the profile, and the questions answered badly come back in later lessons.

## Study tools

Besides the audio lessons, Lectio writes study material from the same documents:

- **Revision sheets**, by chapters or as one card per work or author, at three levels of detail, with a few
  relevant photos that a vision model checks before they are used, and a PDF to print. A sheet covers all the
  chosen material: pages photographed twice are read once, a small model reads everything in batches and lists
  every point to know, points about the same subject coming from different documents become one topic, the plan
  puts each topic in exactly one part (in time order when there are dates, parts of similar weight), a second
  read of the plan returns only corrections (move this point, merge these parts) that the code applies, and
  whatever is still missing at the end is written into the part where it belongs.
- **Written summaries** of a sheet: bullet points, flowing prose, or a mix of the two.
- **"I didn't get it"** on any passage of a sheet or moment of a lesson: it explains again, or says that the
  documents don't cover it.
- **Quick review** cards with spaced repetition, born from the sheets and from wrong answers.
- **Mock tests** in the format of the teacher's real ones, corrected with an estimated grade. Exercises are
  never invented: only those already in the documents are proposed.

In each subject a single **New** button opens a choice between these: audio lesson, revision sheet, summary,
mock test or quick review. The material of a subject can be grouped into folders (one level). When a new file
is clearly about one folder, the server puts it there by itself after reading it, with plain word matching and
no model, so it costs nothing; when it is not clear, the file stays outside and the student decides. A whole
folder or a zip archive can be added at once: both apps open it on the device (subfolders and zips inside zips
too), skip what the server cannot read and say which files were left out, then upload the rest one by one.
HEIC photos from iPhones are accepted everywhere: the server turns them into JPEG with a decode-only library
(pi-heif), so the Windows app does not need the paid HEVC codec.

Everything is written only from the student's documents. They are split into pieces on the server and searched
with embeddings and keywords, with a fixed priority: book pages, then tests, then oral exams, then notes. The
model only receives the selected passages, and every written piece is read again afterwards: sentences that
the documents don't support are rewritten or removed, and fixed rules catch the turns of phrase that sound
machine-written. The numbers in the teacher profile are counted by the code from the actual questions, not
estimated by the model.

## How it is built

- **Server** (`server/`): FastAPI and SQLite in Docker on a home NAS with a low-power CPU and no GPU, so the
  writing happens at the providers. The server reads the files (txt, md, pdf, docx, odt, rtf, images), asks
  Mistral for the lesson plan and script, asks Mistral Voxtral (expressive voice) or one of the free local
  voices for the audio, and assembles a single MP3 with ffmpeg, keeping chapter and question timestamps.
- **Free voices** (`voci/`): a small internal service on the same NAS, with no port open to the outside,
  that reads Italian on the CPU with no internet and no cost: Kyutai Pocket TTS (Italian model, normal and
  24-layer) and Supertonic 3 (male voice M1). It is slower than the paid voice, so the apps say how long a
  lesson will take to prepare with each voice.
- **Android app** (`android/`): the same interface as the Windows app (`pc/ui`) in a WebView, adapted to the phone by
  a thin layer of CSS and JavaScript (`android/ui`), on top of a Kotlin core that holds the token, talks to the
  server and keeps the latest data for when there is no network. A Media3 player pauses at each question, works from
  the lock screen and headphones, and plays downloaded lessons offline. It also takes photos of pages, receives
  files shared from other apps and updates itself.
- **Windows app** (`pc/`): .NET 8 WinForms hosting a WebView2 interface, with drag and drop for files,
  folders and zip archives, and signed self-updates.
- **Docs** (`docs/`): the API contract shared by the three parts, the design guide and the clickable
  prototype. The interface and the docs are in Italian because the app is used in an Italian school.

## Money

The whole tool is meant to cost about 2 euros a month. A monthly cap is checked in one place on the server
before every paid request, including retries and lessons already queued, and the estimated cost is shown
before a lesson is prepared. When the expressive voice would exceed the cap, lessons fall back to a free
voice on the NAS. Without a Mistral key the server runs in a test mode with a fake writer and a robotic local voice, so
everything can be tried at no cost.

## Who did what

Andrea made the product and design decisions (written answers instead of listening only, mandatory or
skippable questions per lesson, the material living in the subject rather than in each lesson, choosing the
material and the kind of lesson, his own instructions for each lesson, which free voices to keep after
listening to samples, folders in each subject and one New button that asks what to make) and tests the
apps in real use. The code was written with Claude Code, which also ran adversarial reviews of each part
before release.

All names and data in the examples and tests are made up. No keys or network addresses are stored in this
repository: they live in local files that git ignores.

## Third-party models

- Kyutai Pocket TTS (https://github.com/kyutai-labs/pocket-tts): code under the MIT licence, model weights
  under CC-BY 4.0, by Kyutai. The Italian voice "Giovanni" is the one shipped with it, made from a Mozilla
Common Voice clip (CC0).
- Supertonic 3 (https://github.com/supertone-inc/supertonic): code under the MIT licence, model under the
  OpenRAIL-M licence, by Supertone.
