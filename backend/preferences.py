"""Batch20: bounded, owner-scoped preference signal; never an eligibility rule."""
from collections import defaultdict
from fractions import Fraction
from sqlalchemy import select
from .models import CookingHistory, Recipe, RecipeIngredient, RecipeCuisine, RecipeMethod
from .recipe_rules import norm

LIMIT = 100
# Narrow culinary-name equivalences, NOT the broad allergy alias dictionary.
_ALIASES = {"牛番茄": "番茄", "西紅柿": "番茄", "板豆腐": "豆腐"}
_STAPLE_SEASONINGS = {"水", "食用油", "油", "鹽", "食鹽"}

def ingredient_key(name):
    key = norm(name)
    return _ALIASES.get(key, key)

def tags(title, ingredients, cuisines=(), methods=()):
    return {
        "title": {norm(title)} - {""},
        "ingredient": {ingredient_key(n) for n in ingredients} - _STAPLE_SEASONINGS - {""},
        "cuisine": set(cuisines),
        "method": set(methods),
    }

class PreferenceProfile:
    """Each completed rating contributes once per distinct tag; shrink sparse evidence."""
    def __init__(self):
        self._totals = defaultdict(lambda: [0, 0])

    def add(self, rating, title, ingredients, cuisines=(), methods=()):
        if type(rating) is not int or not 1 <= rating <= 5:
            return
        for group, values in tags(title, ingredients, cuisines, methods).items():
            for value in values:
                count, total = self._totals[(group, value)]
                self._totals[(group, value)] = [count + 1, total + rating - 3]

    def score(self, title, ingredients, cuisines=(), methods=()):
        # 3 stars = neutral; unknown tags = 0. Two virtual neutral votes damp small samples.
        # Average each group (not sum) so long ingredient lists cannot dominate.
        score = Fraction(0)
        for group, values in tags(title, ingredients, cuisines, methods).items():
            if not values:
                continue
            weight = {"title": 4, "ingredient": 2, "cuisine": 2, "method": 1}[group]
            for value in values:
                count, total = self._totals.get((group, value), (0, 0))
                score += weight * Fraction(total, (count + 2) * len(values))
        return score

    def recipe_score(self, recipe):
        return self.score(recipe["title"], (i["name"] for i in recipe["ingredients"]),
                          recipe.get("cuisine_codes", ()), recipe.get("method_codes", ()))

def load_profile(session, user_id):
    # Latest rated COMPLETIONS, not merely generated recipes or other household members.
    rows = session.execute(
        select(CookingHistory.recipe_id, CookingHistory.rating, Recipe.title)
        .join(Recipe, (Recipe.id == CookingHistory.recipe_id) &
              (Recipe.user_id == CookingHistory.user_id))
        .where(CookingHistory.user_id == user_id, CookingHistory.rating.is_not(None))
        .order_by(CookingHistory.created_at.desc(), CookingHistory.id.desc()).limit(LIMIT)
    ).all()
    profile = PreferenceProfile()
    if not rows:
        return profile
    ids = {r.recipe_id for r in rows}
    ingredients, cuisines, methods = defaultdict(list), defaultdict(list), defaultdict(list)
    for ident, name in session.execute(select(RecipeIngredient.recipe_id, RecipeIngredient.name)
            .where(RecipeIngredient.user_id == user_id, RecipeIngredient.recipe_id.in_(ids))):
        ingredients[ident].append(name)
    # ids were derived from the owner-checked join above; no other recipe ids enter.
    for ident, code in session.execute(select(RecipeCuisine.recipe_id, RecipeCuisine.cuisine_code)
            .where(RecipeCuisine.recipe_id.in_(ids))):
        cuisines[ident].append(code)
    for ident, code in session.execute(select(RecipeMethod.recipe_id, RecipeMethod.method_code)
            .where(RecipeMethod.recipe_id.in_(ids))):
        methods[ident].append(code)
    for ident, rating, title in rows:
        profile.add(rating, title, ingredients[ident], cuisines[ident], methods[ident])
    return profile
