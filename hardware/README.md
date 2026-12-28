# 3D concept model

![Exploded view with every part labelled](../docs/assets/renders/exploded_annotated.jpg)

79 modelled parts, built in Python with [build123d](https://github.com/gumyr/build123d) from `design/params.json`.

| File | Use |
|---|---|
| [assembly.stl](cad/assembly.stl) | Rotate it in GitHub's viewer |
| [assembly.step](cad/assembly.step) | Open in any CAD program; parts are named |
| [general_arrangement.pdf](cad/general_arrangement.pdf) | Dimensioned A3 sheet at 1:1 |
| [general_arrangement.dxf](cad/general_arrangement.dxf) | Front and side views |
| [cad/print/](cad/print) | Case body and lid for printing |
| [parts.json](cad/parts.json) | Size and volume of every part |

`make cad` rebuilds all of it and **fails if any two parts overlap**, apart from listed threads, welds and solder joints.

## Load path

Pole hook → metal spine → load cell → bag link → bag hook. The printed case carries none of the bag's weight, and the
bag link has 1 mm of clearance where it leaves the case. If it touches, the reading is wrong. Hooks, spine and link must
be metal.

![Drawing](../docs/assets/drawing/general_arrangement.png)

## Limits

**Concept only.** Nothing has been printed, machined or fitted, and dimensions are nominal.

- The circuit board is an illustration of the parts needed, not a routed or checked layout.
- The ESP32 antenna sits close to the steel hook thread, which may weaken Wi-Fi. Move it or test it.
- Fasteners, the bag hook joint and the overload stop still need engineering. There is no overload stop in the model.
- The case has no liquid-ingress rating.
