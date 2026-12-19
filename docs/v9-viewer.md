# Explore Targeted and Local

Open [V9](../demo/delta.html) directly from the unpacked demo folder, or visit [the local dashboard](http://127.0.0.1:8794/delta.html) with the server running. The dashboard uses local data and keeps the Live controller library separate until needed.

## Read the two early checkpoints

1. Start with **Pulse**, then select **Blackout**. Both use the same devices as Tile on each seed. The distinction is which sensor readings are available. Compare with **Tile** to isolate the effect of that restriction. Duplex and Rotary use the Pulse schedule with different connectors.
2. In **Can an imperfect controller still improve?**, inspect the rows for one and two replays. The contribution column gives the net change from seeds where the deployments were different and both failed exact equivalence, averaged over **all** seeds. Selecting one of these groups limits the seed list to those trials. A blank group has no examples.
3. Check **How do ties affect the verdict?** A tie in clean pairs can hide different controllers. Distinguish the share of wins among differences from the share across all seeds. Changing a filter cannot change the registered verdict.
4. Use **Compare budgets** to change the metric, family or opponent. **How does Local compare with Myopic?** isolates the one-replay benefit of the diagram. Try **Stress** to check unreliable drawings and **Cold** for the same shuffled devices without a diagram.

## Inspect a seed

Each seed has the same device across methods within its panel. The paid questions can differ. Use the public drawing and the 24 leaders to see why a compatible program might lose to a competing prediction. The actual mapping is disclosed here for diagnosis only. Follow remaining programs at each answer, compare the legal question counts and download the question or visible seed CSV. The full panel export includes all six methods, four budgets and 30 families.

For an archived difference, open Live at the first divergent action. Step through each stream or export a JSON replay and a CSV trace. A separate [Live session](../demo/live.html#v9=70001,1,local,pulse) allows new histories, continuous runs and shortest-disagreement searches. Those do not add observations to the benchmark. The importer checks panel, receipt and model bytes. The unqualified [Live lab](../demo/live.html) retains its earlier default.

The [export command](../REPRODUCE.md) writes a pair, both 476-byte controllers, the public layout and a CSV of charged questions. `device_tick` marks the position subject to remapping. The same event elsewhere in a word may be part of trusted setup or readout. Use the [behavior report](../runs/v9-behavior.json) to inspect cancellations and the flip-only, swap-only and mixed edit patterns. Those slices are descriptive.
