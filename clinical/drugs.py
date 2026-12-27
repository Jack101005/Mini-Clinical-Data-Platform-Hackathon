import re

SALTS = {
    "hydrochloride", "hcl", "sodium", "potassium", "calcium", "magnesium", "maleate", "besylate",
    "mesylate", "succinate", "tartrate", "bitartrate", "citrate", "sulfate", "phosphate", "acetate",
    "fumarate", "bromide", "hydrobromide", "chloride", "hyclate", "monohydrate", "dihydrate",
    "trihydrate", "anhydrous", "disodium", "dipropionate", "propionate", "valerate", "xinafoate",
    "furoate", "nitrate", "lactate", "gluconate", "carbonate", "oxalate", "malate", "medoxomil",
    "dimesylate", "hemihydrate", "pamoate", "stearate", "tromethamine", "estolate", "hydrocholoride",
    "modified", "porcine", "macrocrystals",
}
FORMS = {
    "oral", "tablet", "tablets", "capsule", "capsules", "extended", "release", "delayed", "solution",
    "suspension", "injectable", "injection", "prefilled", "syringe", "auto-injector", "chewable",
    "topical", "cream", "ointment", "gel", "patch", "transdermal", "system", "inhaler", "metered",
    "dose", "inhalant", "powder", "spray", "nasal", "ophthalmic", "otic", "drops", "film", "coated",
    "disintegrating", "lozenge", "pack", "kit", "vaginal", "rectal", "suppository", "pen", "cartridge",
    "product", "for", "mucosal", "sublingual", "buccal", "liquid", "elixir", "syrup", "foam", "lotion",
    "shampoo", "enema", "implant", "intrauterine", "device", "ring", "granules", "packet",
    "drug", "dry", "inhalation", "per",
}
UNIT_WORDS = {
    "hr", "ml", "mg", "mcg", "g", "unt", "actuat", "meq", "l", "day", "hour", "hours", "cm2",
    "mg/ml", "unt/ml", "mg/actuat", "mcg/actuat", "ml/ml", "%", "abuse-deterrent",
}
BRANDS = {
    "camila": "norethindrone", "errin": "norethindrone", "jolivette": "norethindrone",
    "estrostep fe": "ethinyl estradiol / ferrous fumarate / norethindrone",
    "levora": "ethinyl estradiol / levonorgestrel", "seasonique": "ethinyl estradiol / levonorgestrel",
    "natazia": "dienogest / estradiol", "norinyl": "mestranol / norethindrone",
    "ortho tri-cyclen": "ethinyl estradiol / norgestimate", "trinessa": "ethinyl estradiol / norgestimate",
    "yaz": "drospirenone / ethinyl estradiol", "pulmozyme": "dornase alfa", "vitamin b": "vitamin b12",
    "ferrous": "ferrous sulfate", "kyleena": "levonorgestrel", "liletta": "levonorgestrel", "mirena": "levonorgestrel",
    "verzenio": "abemaciclib", "nuvaring": "ethinyl estradiol / etonogestrel",
    "glucophage": "metformin", "fortamet": "metformin", "glumetza": "metformin", "riomet": "metformin",
    "tylenol": "acetaminophen", "advil": "ibuprofen", "motrin": "ibuprofen", "lipitor": "atorvastatin",
}
NOISE = re.compile(r"^(nda\d+|anda\d+|bla\d+|\d+(\.\d+)?|\d+(\.\d+)?[a-z/%]+)$")


def _clean_word(word: str) -> str:
    return word.strip(",;:()").lower()


def _ingredient(part: str) -> str:
    words = [_clean_word(w) for w in part.split()]
    words = [w for w in words if w]
    i = 0
    while i < len(words) and (NOISE.match(words[i]) or words[i] in UNIT_WORDS):
        i += 1
    kept = []
    for w in words[i:]:
        if any(ch.isdigit() for ch in w) or w in FORMS:
            break
        kept.append(w)
    core = [w for w in kept if w not in SALTS] or kept
    name = " ".join(core)
    return BRANDS.get(name, name)


def generic_name(description: str) -> str:
    text = str(description or "")
    text = re.sub(r"\[[^\]]*\]", " ", text)
    if "{" in text:
        parts = re.findall(r"\(([^()]*)\)", text)
    else:
        parts = [re.sub(r"\([^()]*\)", " ", text)]
    pieces = []
    for chunk in parts:
        for part in re.split(r"\s*/\s*", chunk):
            name = _ingredient(part)
            for piece in name.split(" / ") if name else []:
                if piece != "inert ingredients" and piece not in pieces:
                    pieces.append(piece)
    return " / ".join(sorted(pieces))


def contains_drug(generic: str, drug: str) -> bool:
    return drug.lower() in [p.strip() for p in str(generic).split(" / ")]
