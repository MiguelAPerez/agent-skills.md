---
name: app-size-analysis
description: Measure an iOS, iPadOS, watchOS or macOS app bundle, draw where its size goes, and list what would shrink it. Use when the user asks for an app size analysis, "why is the app so big", "where does the size come from", "what can we do to reduce the app size", wants the size drawing again after a change, or types /app-size-analysis. Works on any Xcode project's .app or .xcarchive.
---

# App size analysis

Draws one card in the chat: three tiles, a bar for the whole bundle, and a bar chart for each large binary split by source folder. The template is fixed. Only the data changes. Then it lists what would shrink the app, largest first.

Arguments: a path to an `.app` or `.xcarchive`. With none, find one (step 1).

## 1. Find a shipping build

Measure what ships, never a Debug build: Debug is unoptimized and several times larger.

1. Prefer the newest archive of the app: `ls -dt ~/Library/Developer/Xcode/Archives/*/*.xcarchive`. Archive names can hold a narrow no-break space before AM/PM, so pass the path through a glob (`$(echo …/2026-01-01/MyApp*.xcarchive)`) instead of typing it.
2. Read the archive's `Info.plist` (`plutil -extract ApplicationProperties json -o - …`) and say which version and build you measured.
3. With no archive, build Release for a device into a folder of your own, with debug symbols:
   `xcodebuild build -scheme <Scheme> -configuration Release -destination 'generic/platform=iOS' -derivedDataPath <scratch> CODE_SIGNING_ALLOWED=NO`

## 2. Measure

The script is next to this file. Resolve the skill's folder from this `SKILL.md`'s own path, then run it from the project's folder so source paths come out relative:

```bash
python3 <skill folder>/scripts/app_size.py <App.xcarchive or App.app> > <scratch>/size.json
```

`--dsyms DIR` when the dSYMs aren't in the archive or beside the app, `--root DIR` when you aren't in the project's folder, `--top N` for more folders per binary.

It prints the JSON the drawing takes, plus for each binary: `biggest_files`, `sections_kb` and `notes` (not stripped, no dSYM). Those three are for your write-up, not the drawing.

Read it with these in mind:

- Sizes are bytes on disk divided by 1,048,576. Finder and the App Store divide by 1,000,000, so their numbers read about 5% higher.
- "Zipped" is a floor for the download, not the download. The App Store encrypts the code, which then barely compresses. The real figures are in App Store Connect: the build's **App File Sizes**.
- "Shared generated code" and a single file that looks far too large for its length are the same thing: a whole-module build pins shared helpers (specializations, value witnesses) to one file. Don't report that file as a problem.
- "Swift type names" is the `__swift5_typeref` section. In a SwiftUI app it holds one name for every view type, and long modifier chains make long names.
- An archive is measured before export. Export strips symbols, so the shipped binaries are a little smaller.

## 3. Draw it

Call the `visualize` server's `read_me` (modules `data_viz` and `chart`) if it hasn't been called in this conversation, then `show_widget` with the code below. Replace only the `D` object and the sentence in the `h2`.

Before drawing, tidy the labels in `D` so a person can read them: "MyApp/Views" becomes "SwiftUI views", "Package: Foo" stays, folders of the same kind under 3% of a binary can be merged into one row. Never change a number except to add up rows you merged. Drop `biggest_files`, `sections_kb` and `notes` from `D`. Write `<` as `\u003c` inside the JSON.

```html
<h2 class="sr-only">SUMMARY: installed size, share that is code, and the two largest parts.</h2>
<style>
#az .tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
#az .tile{background:var(--bg-neutral);border-radius:var(--radius);padding:1rem;font-size:13px;color:var(--text-secondary)}
#az .tile div{font-size:24px;font-weight:500;color:var(--text-primary)}
#az h3{font-size:13px;font-weight:400;color:var(--text-secondary);margin:1.25rem 0 6px}
#az .whole{display:flex;gap:2px;border-radius:4px;overflow:hidden}
#az .whole span{height:34px;display:flex;align-items:center;justify-content:center;font-size:12px;overflow:hidden;white-space:nowrap}
#az .key{display:flex;flex-wrap:wrap;gap:14px;margin-top:8px;font-size:12px;color:var(--text-secondary)}
#az .key span{display:flex;align-items:center;gap:4px}
#az .key i{width:10px;height:10px;border-radius:2px}
#az .row{display:grid;grid-template-columns:200px minmax(0,1fr) 62px;gap:10px;align-items:center;margin:5px 0;font-size:13px}
#az .row b{height:14px;border-radius:0 4px 4px 0;display:block}
#az .row .v{text-align:right;color:var(--text-secondary);font-variant-numeric:tabular-nums}
#az .sub{padding-left:14px;color:var(--text-secondary)}
</style>
<div id="az" style="padding:0.5rem 0"></div>
<script>
const D = {
  "tiles": [
    { "label": "Installed size", "value": "71.8 MB" },
    { "label": "Compiled code", "value": "89%" },
    { "label": "Zipped (before encryption)", "value": "30.7 MB" }
  ],
  "bundle": [
    { "label": "App binary", "mb": 44.7, "kind": "code" },
    { "label": "Fonts", "mb": 2.4, "kind": "resource" }
  ],
  "binaries": [
    { "name": "App binary", "mb": 44.7, "rows": [
      { "label": "SwiftUI views", "mb": 17.8, "sub": [ { "label": "Settings", "mb": 1.3 } ] },
      { "label": "Data, symbols, unwind tables", "mb": 7.3 }
    ] }
  ]
};
const CODE = [["#534AB7","#EEEDFE"],["#7F77DD","#26215C"],["#AFA9EC","#26215C"],["#CECBF6","#26215C"]];
const RES = [["#0F6E56","#E1F5EE"],["#1D9E75","#04342C"],["#5DCAA5","#04342C"],["#9FE1CB","#04342C"],["#E1F5EE","#04342C"]];
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const fmt = n => Number(n).toFixed(1);
const root = document.getElementById("az");
const tiles = root.appendChild(el("div", "tiles"));
D.tiles.forEach(t => { const c = tiles.appendChild(el("div", "tile", t.label)); c.appendChild(el("div", "", t.value)); });
root.appendChild(el("h3", "", "The whole bundle"));
const whole = root.appendChild(el("div", "whole")), key = root.appendChild(el("div", "key"));
const total = D.bundle.reduce((s, b) => s + b.mb, 0), used = { code: 0, resource: 0 }, colorOf = {};
D.bundle.forEach(b => {
  const ramp = b.kind === "code" ? CODE : RES, c = ramp[Math.min(used[b.kind]++, ramp.length - 1)];
  colorOf[b.label] = c[0];
  const seg = whole.appendChild(el("span", "", b.mb / total > 0.14 ? b.label + " " + fmt(b.mb) : ""));
  seg.style.cssText = "flex:" + b.mb + ";background:" + c[0] + ";color:" + c[1];
  seg.title = b.label + " " + fmt(b.mb) + " MB";
  const k = key.appendChild(el("span")); k.appendChild(el("i")).style.background = c[0];
  k.appendChild(document.createTextNode(b.label + " " + fmt(b.mb)));
});
D.binaries.forEach((bin, i) => {
  root.appendChild(el("h3", "", "Inside " + bin.name + " (" + fmt(bin.mb) + " MB)"));
  const color = colorOf[bin.name] || CODE[Math.min(i, CODE.length - 1)][0];
  const max = Math.max.apply(null, bin.rows.map(r => r.mb));
  const add = (r, sub) => {
    const row = root.appendChild(el("div", "row"));
    row.appendChild(el("span", sub ? "sub" : "", r.label));
    const bar = row.appendChild(el("div")).appendChild(el("b"));
    bar.style.cssText = "width:" + Math.max(0.5, 100 * r.mb / max).toFixed(1) + "%;background:" + (sub ? "#AFA9EC" : color);
    row.appendChild(el("span", "v", fmt(r.mb) + (sub ? "" : " MB")));
  };
  bin.rows.forEach(r => { add(r, false); (r.sub || []).forEach(s => add(s, true)); });
});
</script>
```

The sample values in `D` are placeholders. Every number in a drawing comes from the script's output for the build you measured.

## 4. Say what would shrink it

After the drawing, one sentence on what it shows, then a table of options, largest saving first: what to change, what it saves, what it costs or risks. Rules:

- **Measure before you promise.** A saving you built and measured is stated as a number. One you didn't is "about", with how you'd measure it. Never add estimates into one total.
- **Follow the bytes.** If 89% is code, lead with code. Don't open with a 0.3 MB image.
- **Check each of these, and report only the ones that apply:**

| Look at | How | Typical fix |
|---|---|---|
| Optimization level | `SWIFT_OPTIMIZATION_LEVEL` for Release in the project | Build once with `SWIFT_OPTIMIZATION_LEVEL=-Osize` on the `xcodebuild` line and compare the binaries. Usually 5 to 15% of the code. Check speed-sensitive paths (parsers, highlighters) afterwards |
| Unstripped binaries | `notes` in the script's output | Usually only the archive: confirm against an exported build before changing settings |
| Dynamic frameworks | A framework in `Frameworks/` used by one binary | Nothing public in a dynamic framework is ever dead-stripped. Link it statically, or merge it (`MERGED_BINARY_TYPE`), unless extensions share it |
| Code that can't run in this build | Folders in the breakdown for features behind a flag that is off | Wrap them in the same compile-time condition |
| Swift type names over 5% of a binary | `Swift type names` row | Long SwiftUI modifier chains and huge `body` trees. Split large bodies into smaller view types; measure, since the gain varies |
| Duplicate images | `md5` the files in each `.imageset` / `.appiconset` | Drop slots that repeat another file (a dark icon identical to the light one) |
| Large images | `xcrun assetutil --info Assets.car`, sorted by `SizeOnDisk` | Re-export, lower the bit depth, or use a vector |
| Fonts | `.ttf` / `.otf` in the bundle | One variable font instead of four static weights; subset to the scripts the app shows |
| Translations | Compare each `.lproj` against the source language | Mostly install size: they compress about 3:1 in the download |
| Bundled data | `Data files`, `Models`, `Audio and video` segments | Download on first use, or compress |

- **Don't suggest turning off reflection metadata in a SwiftUI app.** SwiftUI finds `@State` and other dynamic properties through it.
- Say which build you measured, and anything you couldn't check.

## 5. Drawing it again

When the size changes, run steps 1 to 3 on the new build. If the user wants a comparison, say what moved by row ("ViewModels 5.6 → 4.9 MB") under the new drawing rather than drawing both.
