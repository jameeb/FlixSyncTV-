"""The style list the C1 model is trained with. One model, one style embedding table.

A style only does something once the training data has images for it; the model card lists how many images each
style had (styles with 0 are listed as untrained, so nobody is told the model can do them)."""
STYLES = ["any", "painting", "photograph", "print", "japanese_print", "drawing", "watercolor", "illustration",
          "anime", "manga", "mature_anime", "photoreal", "cinematic", "fantasy", "scifi", "comic", "pixel",
          "3d_render", "poster", "sculpture", "textile", "decorative", "own_work", "kaiju", "handwriting", "billboard", "360_view"]
# New styles are only ever appended, so a model trained on an older list keeps its style ids.

# CVision style -> C1 style (CVision's 15 styles all map to one of these)
CVISION_TO_C1 = {"none": "any", "anime": "anime", "manga": "manga", "mature_anime": "mature_anime",
                 "photoreal": "photoreal", "cinematic": "cinematic", "fantasy": "fantasy", "scifi": "scifi",
                 "illustration": "illustration", "midjourney": "painting", "comic": "comic", "pixel": "pixel",
                 "watercolor": "watercolor", "3d_render": "3d_render", "poster": "poster", "kaiju": "kaiju", "handwriting": "handwriting", "billboard": "billboard", "360_view": "360_view"}
# Styles with no data yet fall back to the closest trained one (documented in the model card)
FALLBACK = {"photoreal": "photograph", "cinematic": "photograph", "manga": "japanese_print", "anime": "japanese_print",
            "illustration": "drawing", "fantasy": "painting", "scifi": "painting", "comic": "print",
            "poster": "print", "mature_anime": "any", "pixel": "any", "3d_render": "any",
            "kaiju": "cinematic", "handwriting": "drawing", "billboard": "photograph", "360_view": "photograph"}
