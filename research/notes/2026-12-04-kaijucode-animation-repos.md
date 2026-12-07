# Kaiju animation repos for AI coding agents — external list note (2026-12-04)

Source: [@kaijucode](https://x.com/kaijucode), status [2128890937497485341](https://x.com/kaijucode/status/2128890937497485341), 2026-12-04T16:35:27Z.

> the most CRACKED open-source animation repos for AI CODING agents, part 2:

The post gives 20 numbered entries. Resolving the `t.co` links yields 19 unique repositories; `darkroomengineering/lenis` appears twice (entries 12 and 20). The post gives no descriptions, licenses, commit dates, or benchmarks. It is a curated link list, not a claim about performance or fit.

## The list, as resolved

| # | Repository | General use |
|---:|---|---|
| 1 | pixijs/pixijs | fast 2D WebGL/WebGPU rendering |
| 2 | pmndrs/react-three-fiber | React renderer for three.js |
| 3 | pmndrs/drei | helper components for R3F |
| 4 | rive-app/rive-wasm | interactive animation runtime (WASM) |
| 5 | LottieFiles/dotlottie-web | Lottie animation playback |
| 6 | midrender/revideo | video generation from code |
| 7 | 3b1b/manim | mathematical animation (Python) |
| 8 | mojs/mojs | motion-graphics library |
| 9 | popmotion/popmotion | motion/animation toolkit |
| 10 | tweenjs/tween.js | tweening library |
| 11 | formkit/auto-animate | zero-config animation |
| 12 | darkroomengineering/lenis | smooth-scroll library |
| 13 | animate-css/animate.css | CSS animation utilities |
| 14 | processing/p5.js | creative-coding / 2D drawing |
| 15 | paperjs/paper.js | vector graphics scripting |
| 16 | fabricjs/fabric.js | object model on HTML5 canvas |
| 17 | svgdotjs/svg.js | SVG manipulation |
| 18 | d3/d3 | data-driven documents |
| 19 | playcanvas/engine | web game engine |
| 20 | darkroomengineering/lenis (duplicate of 12) | smooth-scroll library |

The list spans 2D canvas/WebGL, 3D/game engines, video/UI animation, and data visualization. It is not a trading, market-data, or execution library. No repo description or license is given in the post; the classifications above are general, not a per-repo audit.

## LYTA verdict

**Reject for the paper desk; observe as a general animation/visualization reference. No paper-desk change.**

The current desk is a CLI/JSON paper simulator (`paper_desk_simulator.py --collateral 6`) with the 7/12 gate, 0.05 SOL paper size, and zero-burn/observation-only rules. None of these 19 repos adds market data, an order path, a simulator, or a trading edge. At inspection the post shows 105 likes, 7 reposts, and 2 replies; those are social counts about the list, not market or desk evidence.

The only plausible future use is a separate UI/visualization workstream: D3 for charts, PixiJS/PlayCanvas/R3F/drei for 2D/3D, p5.js for creative coding, and Rive/Lottie/revideo for animation/video. That is a different project and a different decision; it does not belong in the paper-trading path.

For an AI coding agent, the transferable lesson is use-case selection: 2D canvas vs 3D/game vs video/UI animation vs data viz, and check license, activity, and commit data before adopting. The post does not provide that check. The visible text does not name the part 1 source; the separate 2026-11-27 Wasim list (18 repos) is a different source and is not merged here.

Next step: none for the paper desk. Repo update is research-lane docs only: this note, the notes index, `LEARNINGS.md`, `GET_STARTED.md`, and the onboarding test assertion. No x20 change (still 20 rows / 10 sources).