"""Provider runner for `wpforge depth` / `wpforge segment` / `wpforge ai`.

Runs ONLY under the isolated provider venv created by `wpforge ai setup`
(numpy / pillow / onnxruntime / rembg live there, never in the forge core).
The forge core calls it as a subprocess and parses the single JSON object
printed last on stdout:

    ai_runner.py probe
    ai_runner.py depth   <image> <out.png> [--invert]
    ai_runner.py segment <image> <out.png> [--model general|anime] [--invert]

Depth: Depth-Anything-V2-Small ONNX (Apache-2.0), ImageNet-normalised
518x518 input, min-max normalised to grayscale with near = bright - the
convention of WE's stock depthparallax texture (verified 2026-12-06 against
the depth map WE ships in its own depthparallax preview: correlation 0.979).

Segment: rembg ISNet salient-foreground matte (`isnet-general-use` for
photos, `isnet-anime` for illustration), written as a grayscale PNG whose
value is the matte (white = foreground). WE mask textures read the red
channel, so the PNG drops straight into `wpforge mask --image` or, via
`wpforge segment <project>`, becomes a materials/masks texture directly.
"""
import io
import json
import sys
import time


def emit(obj):
    print(json.dumps(obj))
    return 0 if obj.get("ok", True) else 1


def probe():
    import numpy
    import onnxruntime
    import PIL
    import rembg
    return emit({"ok": True, "task": "probe", "python": sys.version.split()[0],
                 "numpy": numpy.__version__, "pillow": PIL.__version__,
                 "onnxruntime": onnxruntime.__version__, "rembg": getattr(rembg, "__version__", "unknown")})


def depth(image, out, invert=False):
    import os
    import numpy as np
    import onnxruntime as ort
    from PIL import Image

    model = os.environ.get("WPFORGE_DEPTH_MODEL")
    if not model:
        return emit({"ok": False, "task": "depth", "error": "WPFORGE_DEPTH_MODEL is not set (the forge core sets it)"})
    t = time.time()
    img = Image.open(image).convert("RGB")
    w0, h0 = img.size
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    x = np.asarray(img.resize((518, 518), Image.BICUBIC), dtype=np.float32) / 255.0
    x = ((x - mean) / std).transpose(2, 0, 1)[None]
    sess = ort.InferenceSession(model, providers=["CPUExecutionProvider"])
    pred = sess.run(None, {sess.get_inputs()[0].name: x})[0][0]
    back = np.asarray(Image.fromarray(pred.astype(np.float32)).resize((w0, h0), Image.BICUBIC), dtype=np.float32)
    lo, hi = float(back.min()), float(back.max())
    norm = ((back - lo) / (hi - lo + 1e-9) * 255).astype(np.uint8)
    if invert:
        norm = 255 - norm
    Image.fromarray(norm, mode="L").save(out)
    return emit({"ok": True, "task": "depth", "seconds": round(time.time() - t, 2),
                 "size": [w0, h0], "inverted": invert, "model": os.path.basename(model)})


def segment(image, out, model_name="general", invert=False):
    from PIL import Image
    from rembg import new_session, remove

    rembg_name = {"general": "isnet-general-use", "anime": "isnet-anime"}[model_name]
    t = time.time()
    data = open(image, "rb").read()
    matte = remove(data, session=new_session(rembg_name), only_mask=True)
    im = Image.open(io.BytesIO(matte)).convert("L")
    if invert:
        import numpy as np
        im = Image.fromarray(255 - np.asarray(im, dtype=np.uint8), mode="L")
    im.save(out)
    import numpy as np
    coverage = float((np.asarray(im, dtype=np.uint8) > 128).mean())   # share of the picture the matte keeps
    return emit({"ok": True, "task": "segment", "seconds": round(time.time() - t, 2),
                 "size": list(im.size), "coverage": round(coverage, 4), "model": rembg_name, "inverted": invert})


def main(argv):
    if not argv:
        return emit({"ok": False, "error": "task required: probe | depth | segment"})
    task, rest = argv[0], argv[1:]
    try:
        if task == "probe":
            return probe()
        if task not in ("depth", "segment") or len(rest) < 2:
            return emit({"ok": False, "error": "usage: ai_runner.py depth|segment <image> <out.png> [options]"})
        image, out, opts = rest[0], rest[1], rest[2:]
        invert = "--invert" in opts
        if task == "depth":
            return depth(image, out, invert)
        model = "general"
        if "--model" in opts:
            model = opts[opts.index("--model") + 1]
        return segment(image, out, model, invert)
    except Exception as e:  # one JSON line whatever went wrong; the core quotes it in its own error
        return emit({"ok": False, "task": task, "error": f"{type(e).__name__}: {e}"})


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
