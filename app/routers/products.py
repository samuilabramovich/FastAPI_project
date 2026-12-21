from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from app.models.products import Product as ProductModel
from app.models.categories import Category as CategoryModel
from app.schemas import Product as ProductSchema, ProductCreate, Review as ReviewSchema
from app.models.reviews import Review as ReviewModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.db_depends import get_async_db
from app.models.users import User as UserModel
from app.auth import get_current_seller


router = APIRouter(
    prefix="/products",
    tags=["products"],
)


@router.get("/", response_model=list[ProductSchema])
async def get_all_products(db:AsyncSession = Depends(get_async_db)):
    """
    Возвращает список всех товаров.
    """
    stmt = select(ProductModel).where(ProductModel.is_active == True)
    result = await db.scalars(stmt)
    return result.all()


@router.post("/", response_model=ProductSchema, status_code=status.HTTP_201_CREATED)
async def create_product(
    product:ProductCreate,
    db:AsyncSession = Depends(get_async_db),
    current_user: UserModel = Depends(get_current_seller)):
    """
    Создаёт новый товар.
    """
    stmt = select(
        CategoryModel.id).where(
            CategoryModel.id == product.category_id,
            CategoryModel.is_active == True)

    if await db.scalar(stmt) is None:
        raise HTTPException(status_code=400, detail="Category not found or inactive")

    db_product = ProductModel(**product.model_dump(), seller_id=current_user.id)
    db.add(db_product)
    await db.commit()
    await db.refresh(db_product)
    return db_product


@router.get("/category/{category_id}", response_model=list[ProductSchema])
async def get_products_by_category(category_id: int, db:AsyncSession = Depends(get_async_db)):
    """
    Возвращает список товаров в указанной категории по её ID.
    """
    stmt = select(CategoryModel.id).where(CategoryModel.id==category_id)
    if await db.scalar(stmt) is None:
        raise HTTPException(status_code=400, detail="Category not found or inactive")

    product_stmt = select(ProductModel).where(
        ProductModel.is_active == True,
        ProductModel.category_id == category_id
    )

    result = await db.scalars(product_stmt)
    return result.all()


@router.get("/{product_id}", response_model=ProductSchema)
async def get_product(product_id: int, db:AsyncSession = Depends(get_async_db)):
    """
    Возвращает детальную информацию о товаре по его ID.
    """

    stmt = select(ProductModel).where(
        ProductModel.id == product_id,
        ProductModel.is_active == True
        )
    product = await db.scalar(stmt)

    if product is None:
        raise HTTPException(status_code=404, detail="Product not found or inactive")

    check_active_category_stmt = select(CategoryModel).where(
        CategoryModel.id == product.category_id,
        CategoryModel.is_active == True
    )

    if await db.scalar(check_active_category_stmt) is None:
        raise HTTPException(status_code=404, detail="Category not found or inactive")

    return product



@router.put("/{product_id}", response_model=ProductSchema)
async def update_product(
    product_id: int,
    product:ProductCreate,
    db:AsyncSession = Depends(get_async_db),
    current_user: UserModel = Depends(get_current_seller)
    ):
    """
    Обновляет товар по его ID.
    """
    product_stmt = select(ProductModel).where(
        ProductModel.is_active == True,
        ProductModel.id == product_id
    )

    product_obj = await db.scalar(product_stmt)

    if product_obj is None:
        raise HTTPException(status_code=404, detail="Product not found or inactive")

    if product_obj.seller_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only update your own products")

    category_stmt = select(CategoryModel).where(
        CategoryModel.is_active == True,
        CategoryModel.id == product_obj.category_id
    )

    if await db.scalar(category_stmt) is None:
        raise HTTPException(status_code=400, detail="Category not found or inactive")

    await db.execute(
        update(ProductModel)
        .where(ProductModel.id == product_id)
        .values(**product.model_dump())
    )

    await db.commit()
    await db.refresh(product_obj)

    return product_obj


@router.delete("/{product_id}", status_code=status.HTTP_200_OK)
async def delete_product(
    product_id: int,
    db:AsyncSession = Depends(get_async_db),
    current_user: UserModel = Depends(get_current_seller)
    ):
    """
    Удаляет товар по его ID.
    """
    product_stmt = select(ProductModel).where(
            ProductModel.is_active == True,
            ProductModel.id == product_id
        )

    product = await db.scalar(product_stmt)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or inactive"
            )

    if product.seller_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete your own products"
            )

    await db.execute(
        update(ProductModel)
        .where(ProductModel.id == product_id)
        .values(is_active=False)
    )

    await db.commit()

    return {"status": "success", "message": "Product marked as inactive"}

@router.get("/{product_id}/reviews", response_model=ReviewSchema)
async def get_product_review(product_id:int, db:AsyncSession = Depends(get_async_db)):
    product_stmt = (
        select(ProductModel)
        .where(
            ProductModel.id == product_id,
            ProductModel.is_active == True,
            )
        )

    product = await db.scalar(product_stmt)
    if product is None:
        raise HTTPException(status_code=404, detail="Not Found")

    category_stmt = (
        select(ReviewModel)
        .where(
            ReviewModel.product_id == product_id,
            ReviewModel.is_active == True,
        )
    )

    return await db.scalar(category_stmt)

