# Live memory lab

Open [live.html](../demo/live.html) in a browser. It works from a local folder and over localhost. The lab executes the saved v2 CPT1 programs on freshly generated paired histories. This is an exploratory tool. It can inspect an individual case passed from the results page. It has no access to the full test bank and cannot update a controller or a score in the research report.

## Catch a failure

1. Under **Stream setup**, choose the smallest replay budget and **Uniform** for the comparison method. Leave the scenario mixed.
2. Check **Pause on first error** and press **Apply & run**. The first action that disagrees with the reference stops the stream, even if the final answers will be correct. State IDs are local to each table. Different IDs alone do not count as an error.
3. Click a column in the two-row timeline to inspect it. The top row is A and the bottom row is B. Red underlining marks a disagreement. Gray is idle. Select **Step** to see the next action or **Finish pair** to reach the final question. The tick log shows the history in reverse chronological order.
4. Save the inputs and current cursor with **Save pair JSON** or download **Export ticks CSV** for the inspected prefix. The JSON file stores the complete pair and controller bytes. Opening it validates the vocabulary, lengths, common terminal query, cursor, seed, method, budget and exact local tables before recomputing the displayed prefix. The viewer never executes code from the file.
5. **Recent failures** retains the latest eight completed pairs with at least one disagreement. Click one to revisit the earliest incorrect tick. **Back to stream** restores the original cursor, paused.

## Controls and interpretation

The stream starts automatically when visible, except with a reduced-motion preference. Switching away pauses playback by default. **Run in background** keeps the generated stream playing while the page is hidden, subject to browser throttling or suspension. Closing or reloading the tab ends the session. Choose 1–250 requested ticks per second. At high speeds the viewer processes several ticks per repaint. **Restart stream** clears the live counters and regenerates the first active pair, paused. Edits to the setup form take effect on **Apply & run**.

Each pair starts with empty memory. A deterministic generator keyed by the stream seed and pair number samples writes, reads and delays. The mixed setting chooses among five constructions. Pending swap compares enabling an exchange with cancelling it. Pending flip carries the flag through new writes. Cancelled edit checks suppression. Reset under load tests stale data, an edit and a second disarmed edit. Missing value pairs an answerable question with an unknown one. These constructions differ from the registered distribution. Repetitions are possible. Scores are descriptive.

The two cards summarize the most recent 100 completed generated pairs. Both correct requires the two final outputs to match the reference. Clean trace requires every output on both histories to match. Revisiting a completed pair cannot add a second count. **Export scores CSV** includes the current window, one row per pair and method. The JSON cursor uses zero-based indexing. Screen and CSV ticks start at one. Blank first-error cells indicate exact action agreement.

**Clean trace gap** is Targeted's complete-pair rate minus the comparison method's rate in this window. Select either exclusive win count to jump to its latest example at the first wrong action. Saved cases, manual tests and archived examples leave the rolling window unchanged. While inspecting, the upper panel uses the inspected models. The score cards still describe the live stream. If those models differ, **Start a fresh stream with the inspected models** applies the inspected model seed, budget and peer to the stream settings and clears the old window.

## Write your own test

Expand **Build a pair**. Use event names or IDs separated by spaces or commas. Sequences must have equal lengths, at most 256 events, and the same final query. For example, the first history should emit RIGHT at the final query. The second should emit LEFT.

~~~text
SET_A0 ARM IDLE FLIP_A QUERY_A
SET_A0 CANCEL IDLE FLIP_A QUERY_A
~~~

**Use current inputs** copies the current pair into the editor. Custom and imported histories run separately and never affect the rolling statistics. Imported JSON is limited to 256 KiB and requires the same bundle of models. If a file is incompatible, the inputs can still be entered manually.

## Find a distinguishing probe

Select a tick in the paired timeline, then choose **Find a probe**. This pauses execution and explores the product of the two reached reference states breadth-first. It returns a shortest shared input sequence that would require different outputs, considering events by ascending ID. If a controller has already reduced both histories to a single state it cannot get both outputs right from there. Press **Test this suffix**, then **Finish pair** to check live. The resulting pair is a private inspection, with no change to the stream scores.

For a three-tick witness, enter `ARM QUERY_A` and `CANCEL QUERY_A` in the editor, click **Inspect pair**, then **Find a probe** while still on the first tick. Both histories have empty slots. The continuation `SET_A0 SWAP QUERY_A` requires UNKNOWN on the armed branch and LEFT on its twin. The reference supplies these required answers. This search does not consult the learned models when choosing the suffix.

## Cases from the results page

Try [this illustrative ARM and CANCEL pair](../demo/live.html#case=%7B%22seed%22%3A%22113%22%2C%22budget%22%3A%2216%22%2C%22peer%22%3A%22predictive%22%2C%22number%22%3A1%2C%22tick%22%3A0%2C%22words%22%3A%5B%5B4%2C9%5D%2C%5B5%2C9%5D%5D%7D) to exercise **Find a probe** with model seed 113, budget 16 and Predictive as comparator.

The v2 report can pass a pair to this page using a URI-encoded JSON object in the `#case=` fragment. Accepted fields are `seed` and `budget` as strings, `peer` as a method name, `number` as a nonnegative integer, `words` as two arrays of event IDs and `tick` as a zero-based index. The fragment is limited to 8,000 characters. The lab uses only its local programs. It recomputes the prefix and opens paused, without scoring this pair in the stream. A link alone provides no provenance guarantee. The sealed campaign files establish the reported results.

## Browser check

Run `python tools/check_live.py` from the project root with Playwright and Chromium installed. The check compares exported trace rows against Python table transitions and independent task outputs, checks deterministic restart, guards against changed replay bytes, tests error pausing and failure recall, fills the 100-pair window and checks the layout down to 320 px.
