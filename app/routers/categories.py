from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from app.models.categories import Category as CategoryModel
from app.models.users import User as UserModel
from app.schemas import Category as CategorySchema, CategoryCreate
from sqlalchemy.ext.asyncio import AsyncSession
from app.db_depends import get_async_db
from app.auth import get_current_admin



router = APIRouter(
    prefix="/categories",
    tags=["catagories"]
)

@router.get("/", response_model=list[CategorySchema])
async def get_all_categories(db: AsyncSession = Depends(get_async_db)):
    """
    Возвращает список всех категорий товаров.
    """
    stmt = select(CategoryModel).where(CategoryModel.is_active == True)
    result = await db.scalars(stmt)
    return result.all()

@router.post("/", response_model=CategorySchema, status_code=status.HTTP_201_CREATED)
async def create_category(
    category: CategoryCreate,
    db: AsyncSession = Depends(get_async_db),
    get_current_user: UserModel = Depends(get_current_admin)
    ):
    """
    Создаёт новую категорию.
    """

    if category.parent_id is not None:
        stmt = select(
            CategoryModel).where(
                CategoryModel.id == category.parent_id,
                CategoryModel.is_active == True
            )
        result = await db.scalars(stmt)
        parent = result.first()

        if parent is None:
            raise HTTPException(status_code=400, detail="Parent category not found")

    db_category = CategoryModel(
        **category.model_dump(),
        created_by_id=get_current_user.id,
        updated_by_id=get_current_user.id
    )
    db.add(db_category)
    await db.commit()

    return db_category


@router.put("/{category_id}", response_model=CategorySchema)
async def update_category(
    category_id: int,
    category: CategoryCreate,
    db: AsyncSession = Depends(get_async_db),
    get_current_user: UserModel = Depends(get_current_admin)
    ):
    """
    Обновляет категорию по её ID.
    """

    stmt = select(CategoryModel).where(
        CategoryModel.id == category_id,
        CategoryModel.is_active == True
    )

    result = await db.scalars(stmt)
    db_category = result.first()
    if db_category is None:
        raise HTTPException(status=404, detail="Category not found")

    if category.parent_id is not None:
        parent_stmt = select(CategoryModel).where(
            CategoryModel.id  == category.parent_id,
            CategoryModel.is_active == True
        )

        parent_result = await db.scalars(parent_stmt)
        db_parent_category = parent_result.first()
        if db_parent_category is None:
            raise HTTPException(status_code=400, detail="Parent category not found")


    update_data = category.model_dump(exclude_unset=True)
    await db.execute(
        update(CategoryModel)
        .where(CategoryModel.id == category_id)
        .values(update_data)
    )
    await db.commit()

    return db_category


@router.delete("/{category_id}", response_model=CategorySchema)
async def delete_category(category_id: int, db: AsyncSession = Depends(get_async_db)):
    """
    Логически удаляет категорию по её ID, устанавливая is_active=False.
    """
    stmt = select(CategoryModel).where(
        CategoryModel.id == category_id,
        CategoryModel.is_active == True
    )
    result = await db.scalars(stmt)
    category = result.first()

    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")

    await db.execute(
        update(CategoryModel)
        .where(CategoryModel.id == category_id)
        .values(is_active=False)
    )
    await db.commit()

    return category
