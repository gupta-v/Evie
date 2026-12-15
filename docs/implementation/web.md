# Web and info tools

Files: `src/tools/web/lookup.py`, `src/tools/info/basic.py`, `services/web/websearch.py`, `weather.py`, `wikipedia.py`.

**Idea.** Answer, do not send the user to a screen. Every tool returns a short text the model turns into one or two spoken sentences: few clean results, no links read out.

## Web search (`websearch.py`)

**How it works.**
1. With `TAVILY_API_KEY`: one Tavily call (6 s timeout) asks for 7 results plus Tavily's own ready answer.
2. Without a key: keyless DuckDuckGo (`ddgs`) for 8 results. It often says "no results" once and then works, so it is tried twice, 0.4 s apart. Measured 1.7-4.6 s.
3. Results are cleaned for speech:
   - ad links dropped;
   - one result per site;
   - titles cleaned;
   - snippets cut at a sentence near 170 characters;
   - at most 4 results, and the answer cut near 420 characters.
4. The tool returns "Answer: ..." (when Tavily gives one), then numbered "title (site): snippet" lines.

**Limits.** The keyless fallback is unofficial scraping and flaky. The Tavily path was never run with a real key.

## Weather (`weather.py`)

**How it works.**
1. Open-Meteo, free, no key. First the place: the geocoder's first match, cached for the session. "Goa" is pinned to Goa, India, because the geocoder returned Genoa, Italy.
2. Then one forecast call with the current reading (temperature, feels-like, weather code, wind, day or night) and today's min, max and rain chance.
3. Weather codes become spoken words ("light rain", "a thunderstorm").
4. The line also gives the local time there and how old the reading is. At night it adds that today's high has passed.
5. Default place: `EVIE_LOCATION`. The model also knows the home city from Hermes' per-turn context.

**Limits.** The geocoder knows towns, not states or regions: add a pin when one comes out wrong.

## Wikipedia (`wikipedia.py`)

**How it works.**
1. LangChain's `WikipediaAPIWrapper` returns the top article, 700 characters.
2. Evie takes "Title: summary", removes empty brackets left where pronunciations were, and cuts at a sentence near 380 characters.
3. A miss is spoken as "I couldn't find a Wikipedia article for X". Measured ~2 s for a hit, ~0.7 s for a miss.
4. The tool description sends stable facts here and anything recent to web search.

**Limits.** langchain-community is being sunset; the wrapper only calls the `wikipedia` package, which can replace it.

## Time (`src/tools/info/basic.py`)
- `get_time`: the local clock. The fast router answers "what time is it" without the model: a model without a clock tool once spent 45 s looking for one.
