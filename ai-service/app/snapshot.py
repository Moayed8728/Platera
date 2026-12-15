from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator


Unit = Literal["G", "ML", "EACH"]
PositiveCount = Annotated[int, Field(strict=True, ge=1)]
Name = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=160)]
Note = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=500)]
Quantity = Annotated[str, StringConstraints(strict=True, pattern=r"^(0|[1-9][0-9]{0,8})(\.[0-9]{1,3})?$")]
Money = Annotated[str, StringConstraints(strict=True, pattern=r"^(0|[1-9][0-9]{0,9})\.[0-9]{2}$")]
Ratio = Annotated[str, StringConstraints(strict=True, pattern=r"^(0|[1-9][0-9]{0,3})(\.[0-9]{1,4})?$")]


def require_text_timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Timestamp must be ISO-8601 text")
    return value


Timestamp = Annotated[AwareDatetime, BeforeValidator(require_text_timestamp)]


class WireModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Amount(WireModel):
    ingredientId: UUID
    quantity: Quantity
    unit: Unit

    @model_validator(mode="after")
    def validate_quantity(self):
        if Decimal(self.quantity) <= 0:
            raise ValueError("Quantity must be positive")
        return self


class Recipe(WireModel):
    id: UUID
    name: Name
    baseServings: PositiveCount
    preparationMinutes: PositiveCount
    provenance: Note
    ingredients: list[Amount] = Field(min_length=1, max_length=100)


class Offer(WireModel):
    id: UUID
    storeId: UUID
    productId: UUID
    ingredientId: UUID | None
    name: Name
    packageQuantity: Quantity
    packageUnit: Unit
    discountedPrice: Money
    availablePackages: PositiveCount
    expiresAt: Timestamp

    @model_validator(mode="after")
    def validate_package(self):
        quantity = Decimal(self.packageQuantity)
        if quantity <= 0 or Decimal(self.discountedPrice) <= 0:
            raise ValueError("Package and price must be positive")
        if self.packageUnit == "EACH" and quantity != quantity.to_integral_value():
            raise ValueError("EACH packages require a whole-unit quantity")
        return self


class Ingredient(WireModel):
    id: UUID
    name: Name
    aliases: list[Name] = Field(max_length=50)


class Substitution(WireModel):
    ingredientId: UUID
    replacementId: UUID
    unit: Unit
    ratio: Ratio
    condition: Note
    rationale: Note


class Snapshot(WireModel):
    referenceTime: Timestamp
    text: Note
    recipes: list[Recipe] = Field(max_length=200)
    listings: list[Offer] = Field(max_length=1000)
    ingredients: list[Ingredient] = Field(max_length=500)
    substitutions: list[Substitution] = Field(max_length=500)

    @model_validator(mode="after")
    def validate_references(self):
        known = {ingredient.id for ingredient in self.ingredients}
        if (len(known) != len(self.ingredients)
                or len({recipe.id for recipe in self.recipes}) != len(self.recipes)
                or len({offer.id for offer in self.listings}) != len(self.listings)):
            raise ValueError("Duplicate identifiers")
        names = [name.casefold() for item in self.ingredients for name in [item.name, *item.aliases]]
        if len(set(names)) != len(names):
            raise ValueError("Ingredient names and aliases must be unambiguous")
        for recipe in self.recipes:
            required = {amount.ingredientId for amount in recipe.ingredients}
            if len(required) != len(recipe.ingredients) or not required <= known:
                raise ValueError("Unknown or repeated recipe ingredient")
        for offer in self.listings:
            if offer.expiresAt <= self.referenceTime or (offer.ingredientId is not None and offer.ingredientId not in known):
                raise ValueError("Expired listing or unknown ingredient")
        pairs = {(item.ingredientId, item.replacementId) for item in self.substitutions}
        if len(pairs) != len(self.substitutions):
            raise ValueError("Duplicate substitution")
        for item in self.substitutions:
            if not {item.ingredientId, item.replacementId} <= known or item.ingredientId == item.replacementId:
                raise ValueError("Invalid substitution identifiers")
            if Decimal(item.ratio) <= 0:
                raise ValueError("Substitution ratio must be positive")
        return self


class Receipt(WireModel):
    status: Literal["validated"] = "validated"
    recipes: int
    listings: int
    ingredients: int
    substitutions: int
