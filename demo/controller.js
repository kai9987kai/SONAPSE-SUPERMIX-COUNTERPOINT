// Interpret the embedded bytes directly. No trace files, requests or storage.
function openCounterpoint(model) {
  const data = model?.bytes;
  if (!Array.isArray(data) || data.some(x => !Number.isInteger(x) || x < 0 || x > 255)) {
    throw new Error("Missing or invalid model.js. Run python tools/make_demo.py --table PATH.");
  }
  const count = data[4];
  if (String.fromCharCode(...data.slice(0, 4)) !== "CPT1" || count < 1 || count > 39 ||
      data[5] !== 13 || data[6] || data[7] || data.length !== 8 + 26 * count) {
    throw new Error("Unsupported CPT1 header or table length.");
  }
  function cell(state, event) {
    const offset = 8 + 2 * (13 * state + event);
    return {offset, next: data[offset], action: data[offset + 1]};
  }
  for (let s = 0; s < count; s++) {
    for (let x = 0; x < 13; x++) {
      const {next, action} = cell(s, x);
      if (next >= count || action > 3 || (x === 12 && (next || action))) {
        throw new Error("Invalid CPT1 transition.");
      }
    }
  }

  // Hand-authored calibration fixture. The only meaningful writes are the cues.
  const suffix = [5, 6, ...Array(8).fill(8), 9];
  const words = [[0, ...suffix], [1, ...suffix]];
  const keep = cell(0, 0).next;
  const drop = cell(0, 1).next;
  const canMerge = keep !== drop && drop !== 0;
  function run(merge) {
    return words.map((word, branch) => {
      let state = 0;
      const frames = [{after: 0}];
      word.forEach((event, i) => {
        const {offset, next, action} = cell(state, event);
        const expected = i === word.length - 1 ? 1 + branch : 0;
        const after = merge && canMerge && next === drop ? keep : next;
        frames.push({event, before: state, after, next, action, expected, offset,
                     wrong: expected !== action});
        state = after;
      });
      return frames;
    });
  }
  return {count, keep, drop, canMerge, words, run};
}
