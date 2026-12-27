"""Idempotent trusted food-composition catalog loader (IFCT 2017 / USDA FDC reference)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.models import FoodItem, FoodNutrition

_DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "food_composition.json"


def load_food_catalog_data() -> list[dict]:
    with _DATA_FILE.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def seed_food_catalog(db: Session, *, dry_run: bool = False) -> dict[str, int]:
    """Insert missing reference food items & nutrition rows idempotently."""
    records = load_food_catalog_data()
    existing = {
        row.food_key: row
        for row in db.query(FoodItem).options(joinedload(FoodItem.nutrition)).all()
    }
    inserted = 0
    skipped = 0
    for rec in records:
        key = rec["food_key"]
        if key in existing:
            skipped += 1
            continue
        inserted += 1
        if dry_run:
            continue
        nutr = rec["nutrition"]
        item = FoodItem(
            food_key=key,
            name=rec["name"],
            category=rec["category"],
            dietary_tags_json=json.dumps(rec.get("dietary_tags", [])),
            allergens_json=json.dumps(rec.get("allergens", [])),
            intolerances_json=json.dumps(rec.get("intolerances", [])),
            default_texture=rec["default_texture"],
            cookable_min_texture=rec["cookable_min_texture"],
            typical_serving_g=float(rec.get("typical_serving_g", 100.0)),
            household_unit=rec.get("household_unit", "100g"),
            cost_tier=rec.get("cost_tier", "low"),
            source_reference=rec.get("source_reference", "IFCT 2017 / USDA FDC"),
            is_verified=True,
        )
        db.add(item)
        db.flush()
        db.add(
            FoodNutrition(
                food_item_id=item.id,
                calories_kcal=float(nutr["calories_kcal"]),
                protein_g=float(nutr["protein_g"]),
                carbs_g=float(nutr["carbs_g"]),
                fat_g=float(nutr["fat_g"]),
                fiber_g=float(nutr.get("fiber_g", 0.0)),
                calcium_mg=float(nutr.get("calcium_mg", 0.0)),
                iron_mg=float(nutr.get("iron_mg", 0.0)),
                sodium_mg=float(nutr.get("sodium_mg", 0.0)),
                potassium_mg=float(nutr.get("potassium_mg", 0.0)),
                vitamin_c_mg=float(nutr.get("vitamin_c_mg", 0.0)),
                vitamin_d_mcg=float(nutr.get("vitamin_d_mcg", 0.0)),
            )
        )
    if not dry_run and inserted > 0:
        db.commit()
    return {"total_in_file": len(records), "inserted": inserted, "skipped": skipped}


def get_verified_food_map(db: Session) -> dict[str, FoodItem]:
    rows = (
        db.query(FoodItem)
        .options(joinedload(FoodItem.nutrition))
        .filter(FoodItem.is_verified.is_(True))
        .all()
    )
    return {row.food_key: row for row in rows if row.nutrition is not None}


def list_catalog_foods(
    db: Session,
    *,
    search: Optional[str] = None,
    category: Optional[str] = None,
) -> list[FoodItem]:
    q = db.query(FoodItem).options(joinedload(FoodItem.nutrition)).filter(FoodItem.is_verified.is_(True))
    if category:
        q = q.filter(FoodItem.category == category)
    if search:
        term = f"%{search.strip().lower()}%"
        q = q.filter(FoodItem.name.ilike(term) | FoodItem.food_key.ilike(term))
    return q.order_by(FoodItem.category, FoodItem.name).all()


if __name__ == "__main__":
    import argparse
    from app.database import SessionLocal

    parser = argparse.ArgumentParser(description="Seed Denture360 verified food composition catalog.")
    parser.add_argument("--dry-run", action="store_true", help="Report counts without modifying the database.")
    args = parser.parse_args()

    session = SessionLocal()
    try:
        result = seed_food_catalog(session, dry_run=args.dry_run)
        print(json.dumps({"dry_run": args.dry_run, **result}))
    finally:
        session.close()
