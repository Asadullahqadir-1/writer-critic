# Writer and Critic

Two AI roles work together: one writes, the other marks it, until the draft is good enough.

Runs on your own computer with a free local model. No API key, no paid service.

## Set up

Install [Ollama](https://ollama.com) and Python 3.11 or newer, then:

```
ollama create local-ai -f Modelfile
pip install -r requirements.txt
```

If your computer is slow, set the environment variable `OLLAMA_TIMEOUT` to the number of seconds to wait
for a reply. Without it, that is 300.

## Use it

```
python agents.py "Explain how rainbows form to a 10 year old" --words 120
python agents.py "Invite the neighbours to a street party" --tone "warm and simple"
```

Add `--must "Monday, free entry"` for words that have to be in the text. Code checks them, not the model.
`--avoid "very, really"` does the opposite.

Add `--at-least 100` if the text must not be too short, and `--sentence 20` if no sentence may have
more than 20 words. Code counts both.

To improve a text you already have, add `--draft mine.txt`.

Add `--show` to print the draft of every round, so you can see what the editor changed.

For a longer brief, put it in a file and run `python agents.py "@brief.txt"`.

Add `--log rounds.json` to keep every draft with its marks.

Add `--save rainbow.md` to keep the best draft in a new file.

## How it works

1. The writer produces a draft.
2. The critic marks it for the brief, clarity and detail, and lists up to three fixes.
3. The writer revises. This repeats until every mark is 4 or more, or the rounds run out.
   `--pass 5` is stricter.
4. The best draft is kept, because a rewrite is sometimes worse.

## Limits

- Both roles use the same model, so the critic shares the writer's blind spots.
- The critic judges the writing, not the facts. Check facts yourself.
- The automated tests (`pytest`) use a stand-in for the model. Answer quality with a real model
  has not been measured.
