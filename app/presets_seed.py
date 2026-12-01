"""Default house presets.

These are starting values for a typical home kitchen. Edit them in the app's
Presets tab so they match how *your* kitchen actually cooks; the estimator sends
the current values to the model as context with every estimate.
"""

DEFAULT_PRESETS = [
    # --- Measures: the single biggest accuracy lever --------------------------
    ("measures", "tsp", "Our teaspoon", 5, "ml", "Level spoon. Heaped is about 1.5x."),
    ("measures", "tbsp", "Our tablespoon", 15, "ml", ""),
    ("measures", "katori", "Katori / small bowl (full)", 150, "ml", ""),
    ("measures", "ladle", "Serving ladle (karchhi), one scoop", 60, "ml", ""),
    ("measures", "cup", "Tea / coffee cup", 150, "ml", ""),
    ("measures", "glass", "Drinking glass", 250, "ml", ""),

    # --- Cooking fats -----------------------------------------------------------
    ("fats", "oil_type", "Everyday cooking oil", 0, "", "e.g. sunflower / mustard / groundnut. ~9 kcal per g, 1 tbsp oil = 13.5 g."),
    ("fats", "oil_tadka", "Oil/ghee for a tadka (tempering) per pot of dal", 1.5, "tbsp", "Pot serves about 4."),
    ("fats", "oil_sabzi", "Oil for a dry sabzi / stir-fry per pan", 2, "tbsp", "Pan serves about 3-4."),
    ("fats", "oil_gravy", "Oil for an onion-tomato gravy base per pot", 3, "tbsp", "Curries, rajma, chole, chicken curry."),
    ("fats", "oil_shallow_fry", "Shallow-fry oil absorbed", 8, "% of food weight", "Cutlets, parathas on tawa, fried eggs."),
    ("fats", "oil_deep_fry", "Deep-fry oil absorbed (plain)", 12, "% of food weight", "Puri, fries."),
    ("fats", "oil_deep_fry_batter", "Deep-fry oil absorbed (battered)", 20, "% of food weight", "Pakoras, bhajia, tempura."),
    ("fats", "ghee_roti", "Ghee on a roti if 'with ghee'", 1, "tsp", ""),
    ("fats", "butter_toast", "Butter per slice of toast", 7, "g", ""),

    # --- Sweeteners -------------------------------------------------------------
    ("sweeteners", "sugar_tea", "Sugar per cup of tea", 1.5, "tsp", "~4 g per level tsp."),
    ("sweeteners", "sugar_coffee", "Sugar per cup of coffee", 1, "tsp", ""),
    ("sweeteners", "sugar_dessert", "Sugar in a homemade dessert per pot (kheer, halwa)", 100, "g", "Pot serves about 4-6."),
    ("sweeteners", "jaggery_dal", "Jaggery in dal / sambar per pot", 10, "g", "Set to 0 if you don't add any."),
    ("sweeteners", "honey_spoon", "Honey per spoon", 7, "g", "Per level tsp (~21 g per tbsp)."),

    # --- Dairy ------------------------------------------------------------------
    ("dairy", "milk_fat", "Milk we use, fat %", 3, "%", "Toned 3%, double-toned 1.5%, full cream 6%."),
    ("dairy", "milk_tea", "Milk per cup of tea", 60, "ml", ""),
    ("dairy", "milk_coffee", "Milk per cup of coffee", 100, "ml", ""),
    ("dairy", "curd", "Curd / yogurt", 0, "", "Homemade from the milk above unless noted."),
    ("dairy", "paneer", "Paneer", 0, "", "Full-fat (~265 kcal/100 g). Note if you use low-fat."),
    ("dairy", "cream_gravy", "Cream in a rich gravy per pot", 50, "ml", "Malai, fresh cream. 0 if you don't."),

    # --- Salt, sauces & condiments ---------------------------------------------
    ("salt_sauces", "salt_dish", "Salt per pot of curry / dal", 1.25, "tsp", "Pot serves about 4. ~5.5 g salt per tsp."),
    ("salt_sauces", "salt_rice", "Salt in rice per pot", 0.5, "tsp", ""),
    ("salt_sauces", "pickle", "Pickle (achar) per serving", 15, "g", "Oily; ~1/3 is oil."),
    ("salt_sauces", "ketchup", "Ketchup / sauce per serving", 15, "g", ""),
    ("salt_sauces", "soy_sauce", "Soy sauce per pan", 1, "tbsp", ""),

    # --- Raw to cooked ratios (weight) -----------------------------------------
    ("raw_cooked", "rice", "Rice, raw to cooked weight", 3, "x", "100 g raw ~ 300 g cooked."),
    ("raw_cooked", "pasta", "Pasta, dry to cooked weight", 2.25, "x", ""),
    ("raw_cooked", "dal", "Dal (lentils), raw to cooked weight", 4, "x", "Thin dal ~5x, thick ~3x."),
    ("raw_cooked", "beans", "Rajma / chole (dried), raw to cooked weight", 2.3, "x", ""),
    ("raw_cooked", "oats", "Oats porridge, dry to cooked weight", 4, "x", ""),
    ("raw_cooked", "meat", "Chicken / meat, raw to cooked weight", 0.75, "x", "Loses ~25% water."),

    # --- Breads & spreads -------------------------------------------------------
    ("breads", "roti", "Roti / chapati, one cooked", 35, "g", "Whole wheat atta, ~25 g flour."),
    ("breads", "paratha", "Plain paratha, one", 80, "g", "Includes oil/ghee from the tawa."),
    ("breads", "stuffed_paratha", "Stuffed paratha, one", 120, "g", ""),
    ("breads", "naan", "Naan, one", 90, "g", ""),
    ("breads", "puri", "Puri, one", 25, "g", "Deep fried."),
    ("breads", "bread_slice", "Bread slice", 30, "g", "Note white or brown."),
    ("breads", "peanut_butter", "Peanut butter / spread per slice", 15, "g", ""),

    # --- Extras, garnishes, coatings -------------------------------------------
    ("extras", "cashew_paste", "Cashew / nut paste in a rich gravy per pot", 30, "g", ""),
    ("extras", "coconut", "Grated coconut per dish when used", 30, "g", "Fresh."),
    ("extras", "coconut_milk", "Coconut milk per pot when used", 200, "ml", "Full fat unless noted."),
    ("extras", "fried_onion", "Fried onions (birista) per biryani pot", 50, "g", ""),
    ("extras", "batter", "Besan / flour batter coating", 25, "% of food weight", "Pakoras, fritters."),
    ("extras", "egg", "Egg, one", 50, "g", "Edible part of a medium egg."),
    ("extras", "chicken_skin", "Chicken cooked with skin?", 0, "", "0 = skinless, 1 = with skin."),

    # --- Drinks -----------------------------------------------------------------
    ("drinks", "tea", "Our usual tea", 0, "", "Uses milk and sugar presets above."),
    ("drinks", "lassi", "Glass of lassi", 250, "ml", "Sweet unless noted."),
    ("drinks", "juice", "Glass of juice", 200, "ml", ""),
    ("drinks", "beer", "Beer serving", 330, "ml", ""),
    ("drinks", "wine", "Wine pour", 150, "ml", ""),
    ("drinks", "spirit", "Spirit peg", 30, "ml", ""),
]

DEFAULT_HOUSE_NOTES = (
    "We cook at home most days. Assume home-style portions of oil and salt as set "
    "in the presets unless the description says otherwise."
)
