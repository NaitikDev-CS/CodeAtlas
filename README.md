# CodeAtlas

### Every codebase has a story. Find the plot.

<p align="center">
  <img src="public/codeatlas-icon.png" alt="The CodeAtlas gold-and-purple orbit emblem" width="144">
</p>

CodeAtlas is a local-first workspace for making complicated software easier to
understand. It maps the pieces of a project, shows how they connect, and gives
you somewhere to start when a codebase feels more like a maze than a map.

It started with a familiar developer ritual: search for a function, follow an
import, open another file, follow another import—and eventually realize you have
forgotten what you were looking for. If you have ever used `grep` as a compass
at 2 a.m., you know the feeling.

## The idea behind the map

As a project grows, its files, functions, classes, and dependencies start
behaving like a small world of their own. The important parts are not just the
individual files; they are the paths between them.

CodeAtlas reads supported source files and turns those paths into an
interactive architecture map. You can follow relationships, inspect the
source, spot structural patterns, and get a clearer picture of how the project
fits together. Think of it as a lantern for the codebase—not a magic wand that
rewrites it while you are not looking.

Understanding is the first step. CodeAtlas also helps you ask better questions:
what is connected to this component, what might be affected by a change, and
where could this design be improved?

CodeAtlas is not another code editor or a chatbot floating outside your work.
It is meant to be a map beside the work: a place to explore what exists, think
through what could change, and find a sensible next step.

## What you can do with it

- **Explore architecture:** view modules, imports, calls, classes, and
  dependencies as an interactive graph.
- **Read the source in context:** browse files, inspect symbols, and move
  between a component and its surrounding code.
- **Find useful clues:** review complexity, duplication, security-related
  findings, unresolved references, circular dependencies, and hotspots.
- **Compare project versions:** upload two snapshots and see which files and
  symbols were added or removed.
- **Think through changes:** trace direct and indirect impact, inspect paths,
  analyse a diff, and save impact reports.
- **Ask Astra:** get contextual explanations using retrieved project
  information and selected source excerpts.

Today, the built-in analysis supports Python, JavaScript, and TypeScript.
Language and framework understanding is still growing, so treat unresolved
references and inferred relationships as clues—not as proven facts.

## What the compass points toward

- **Understand** the shape of a project and how its parts connect.
- **Analyse** the signals hiding in complexity, dependencies, and findings.
- **Predict** which areas a change might reach.
- **Improve** code through clearer explanations and better-informed decisions.
- **Verify** important findings against the source and your tests.

### Change Impact Intelligence

A small code change can travel farther than it looks. CodeAtlas traces the
relationships it can confirm and shows which components may be affected.
Scenario analysis is explicitly hypothetical; it is a way to think ahead, not
a promise that every runtime consequence has been found.

The goal is simple: make it easier to ask *“what could this touch?”* before the
change becomes *“why is production doing that?”*

## Meet Astra

The assistant is called **Astra**. Astra is a guide through the project map, not an all-knowing oracle.
Answers are grounded in the analysis and context CodeAtlas provides, and should
distinguish evidence from a guess.

You choose the provider in **Settings**: OpenAI, Anthropic, Google Gemini, xAI,
DeepSeek, or a custom OpenAI-compatible service. You can discover models and
show only those identified as free. Pricing and free-tier access change, so
unknown pricing is left out of that filter rather than being labelled free by
wishful thinking.

Settings also lets you choose Astra's voice: **Formal**, **Casual**,
**Super memes**, or **Great wizard**. Pick a style and save it; the evidence
rules stay put, even when Astra is speaking in wizard robes.

### Add your API key

1. Open **Settings** in CodeAtlas.
2. Choose your provider.
3. Enter its API key and save. The key is kept in your operating system's
   credential store; CodeAtlas does not put it in SQLite or send it back to the
   browser.
4. Refresh the model list, choose a model, and select **Use model**.

API access and consumer chat subscriptions are different things. A free
ChatGPT, Gemini, Claude, or Grok website plan does not automatically make its
API free. Provider quotas, region, account eligibility, and prices still apply.

### Use a local model with LM Studio

You do not need an API key for a local LM Studio server:

1. Start LM Studio and load a model.
2. Start its local server.
3. In CodeAtlas **Settings**, choose **Custom OpenAI-compatible**.
4. Set the base URL to `http://127.0.0.1:1234/v1`.
5. Enter the model ID shown by LM Studio. Leave the API key blank.
6. Save the provider and choose the model.

If model discovery is unavailable, you can type the model ID yourself. The
server needs to be running whenever you ask Astra a question. Sadly, Astra has
not learned to summon your GPU while you are away.

For a remote custom endpoint, use HTTPS. You can also mark a custom endpoint as
free or local if you want its models to appear in the free-only filter.

### Environment setup, if you already use it

Website Settings are the normal way to configure AI. The older
`CODEATLAS_AI_BASE_URL`, `CODEATLAS_AI_API_KEY`, and `CODEATLAS_AI_MODEL`
environment variables are still supported as a starting configuration for a
custom endpoint.

## Get started on Windows

Install **Python 3.11+** and **Node.js 20.19+ or 22.12+** once. Then download
and extract the CodeAtlas project, open PowerShell in its folder, and run this
single setup command:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Install-CodeAtlas.ps1
```

The installer creates the private Python environment, installs the app and
website dependencies, and adds CodeAtlas shortcuts to your desktop and Start
Menu. Keep the extracted project folder where it is: the shortcuts launch the
app from that folder.

After setup, double-click the **CodeAtlas** desktop shortcut (or find it in the
Start Menu). It starts the local services and opens CodeAtlas in your browser.
The first install needs an internet connection to download dependencies; later
launches use the installed copies.

To launch without a shortcut, run
`.\scripts\Launch-CodeAtlas.ps1` from the project folder. To stop the local
services, run `.\scripts\Stop-CodeAtlas.ps1`.

If you only want a shortcut for the Start Menu or desktop, you can rerun the
installer with `-SkipDesktop` or `-SkipStartMenu`.

### Run the services yourself

If you prefer two terminals, activate the virtual environment in the first
terminal and run:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

In the second terminal, from the project folder:

```powershell
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). To use the launch
shortcut's managed services again, stop them first with
`.\scripts\Stop-CodeAtlas.ps1`.

## Your first reading

1. Choose **Analyze project** or **Upload ZIP**.
2. Select a ZIP archive of your source. The current upload limit is 100 MB.
3. Start with **Overview**, then follow the sidebar to the architecture map,
   code explorer, review findings, insights, or impact reports.
4. Select a component to inspect its relationships and source context.
5. Open **Astra** when you want an explanation. Configure a provider first if
   you want an AI response.

The static analysis runs locally. Source code is not sent to an AI provider
during analysis. When you submit a question, the request can include your
question, recent conversation, retrieved project metadata, and selected source
context. A file-scoped question may include the whole selected file when no
line range is specified.

## The look and the name

The app wears obsidian, violet, and warm gold: a little night sky, a little
old-world map room. The orbit around the **A** is the idea in miniature—one
system, many connected paths, easier to navigate when you can see the whole
shape.

An atlas does not choose your destination. It helps you understand the terrain
before you set out. CodeAtlas is meant to do the same for software: help you
understand what is there, notice what might be better, and make changes with
more confidence.

## A few honest boundaries

- Analysis is static. It does not execute uploaded source code.
- Python, JavaScript, and TypeScript support is evolving; framework resolution
  and language-specific rules are not exhaustive.
- Some relationships cannot be resolved. CodeAtlas keeps those separate from
  confirmed findings.
- Change scenarios are hypotheses, not guarantees about runtime behaviour.
- CodeAtlas currently analyses ZIP uploads; it does not watch a local Git
  checkout or inspect Git history.
- Astra can be wrong. Check important answers against the cited source and
  actual tests.
- AI providers may charge for API use. Check your provider's current pricing
  and usage limits.

## For contributors

Run the backend tests and build the frontend with:

```powershell
python -m pytest -q
npm run build
```

Uploaded files and the SQLite database are kept locally under `data/` by
default. ZIP traversal is rejected, and dependencies, caches, build output,
and VCS metadata are excluded from analysis.

## The last word

**The code never forgets. Now, neither do you.**
