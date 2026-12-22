from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from app.models.products import Product as ProductModel
from app.models.categories import Category as CategoryModel
from app.models.reviews import Review as ReviewModel
from app.schemas import Review as ReviewSchema, ReviewCreate
from sqlalchemy.ext.asyncio import AsyncSession
from app.db_depends import get_async_db
from app.models.users import User as UserModel
from app.auth import get_current_buyer, get_current_user
from app.services.rating import update_product_rating

router = APIRouter(
    prefix="/reviews",
    tags=["reviews"],
)

@router.get("/", response_model=list[ReviewSchema])
async def get_all_reviews(db:AsyncSession = Depends(get_async_db)):
    stmt = select(ReviewModel).where(ReviewModel.is_active == True)
    results = await db.scalars(stmt)
    return results.all()

@router.post("/", response_model=ReviewSchema)
async def create_review(
    review:ReviewCreate,
    db:AsyncSession = Depends(get_async_db),
    current_user: UserModel = Depends(get_current_buyer),
    ):

    product_stmt = select(ProductModel).where(
        ProductModel.id == review.product_id,
        ProductModel.is_active == True
    )
    product = await db.scalar(product_stmt)
    if not product:
        raise HTTPException(status_code=400, detail="Product not found or inactive")

    review_stmt = (
        select(ReviewModel)
        .where(
            ReviewModel.product_id == review.product_id,
            ReviewModel.user_id == current_user.id,
            ReviewModel.is_active == True
        )
    )

    if await db.scalar(review_stmt) is not None:
        raise HTTPException(status_code=400, detail="You have already reviewed this product")

    if review.grade < 1 or review.grade > 5:
        raise HTTPException(status_code=422, detail="Grade must be between 1 and 5")

    product_review = ReviewModel(**review.model_dump(), user_id=current_user.id)

    db.add(product_review)
    await update_product_rating(db=db, product_id=review.product_id)
    await db.commit()
    await db.refresh(product_review)

    return product_review

@router.delete("/{review_id}", status_code=status.HTTP_200_OK)
async def delete_review(
    review_id: int,
    db: AsyncSession = Depends(get_async_db),
    current_user: UserModel = Depends(get_current_user)
):
    stmt = (
    select(ReviewModel)
    .where(
        ReviewModel.is_active == True,
        ReviewModel.id == review_id)
    )

    review = await db.scalar(stmt)

    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")

    if current_user.role != "admin" and review.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    await db.execute(
       update(ReviewModel)
       .where(ReviewModel.id == review_id)
       .values(is_active = False)
    )

    await update_product_rating(db=db, product_id=review.product_id)

    await db.commit()

    return {"message": "Review deleted"}



