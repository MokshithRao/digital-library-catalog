from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from datetime import datetime

from dependencies import get_db
from auth_dependencies import get_current_user, require_admin
from models import Book, BorrowRecord
from template_config import templates

router = APIRouter()


# Allow a logged-in user to borrow an available book.
@router.post("/{book_id}/borrow")
def borrow_book(
    book_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    book = db.query(Book).filter(Book.id == book_id).first()

    if not book:
        raise HTTPException(
            status_code=404,
            detail="Book not found."
        )

    # Check whether any copies are available.
    if book.available_copies <= 0:
        raise HTTPException(
            status_code=400,
            detail="This book is currently unavailable."
        )

    # Create a borrowing record for the current user.
    borrow_record = BorrowRecord(
        user_id=current_user.id,
        book_id=book.id
    )

    # Reduce the available copy count.
    book.available_copies -= 1

    db.add(borrow_record)
    db.commit()

    return RedirectResponse(
        url=f"/books/{book.id}",
        status_code=303
    )



# Allow a user to return a book they have borrowed.
@router.post("/{book_id}/return")
def return_book(
    book_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    book = db.query(Book).filter(Book.id == book_id).first()

    if not book:
        raise HTTPException(
            status_code=404,
            detail="Book not found."
        )

    # Find an active borrowing record for this user and book.
    borrow_record = db.query(BorrowRecord).filter(
        BorrowRecord.book_id == book_id,
        BorrowRecord.user_id == current_user.id,
        BorrowRecord.returned_at.is_(None)
    ).first()

    if not borrow_record:
        raise HTTPException(
            status_code=400,
            detail="You have not borrowed this book."
        )

    # Record the return date.
    borrow_record.returned_at = datetime.utcnow()

    # Increase the available copy count.
    book.available_copies += 1

    db.commit()

    return RedirectResponse(
        url=f"/books/{book.id}",
        status_code=303
    )



# Display the borrowing history of the logged-in reader.
@router.get("/my-borrowings")
def my_borrowings(
    request: Request,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Retrieve all borrowing records belonging to the current user.
    borrow_records = db.query(BorrowRecord).filter(
        BorrowRecord.user_id == current_user.id
    ).order_by(
        BorrowRecord.borrowed_at.desc()
    ).all()

    return templates.TemplateResponse(
        name="my_borrowings.html",
        request=request,
        context={
            "current_user": current_user,
            "borrow_records": borrow_records
        }
    )


# Display all borrowing records for administrators.
@router.get("/admin")
def admin_borrowings(
    request: Request,
    current_user=Depends(require_admin),
    db: Session = Depends(get_db)
):
    borrow_records = db.query(BorrowRecord).order_by(
        BorrowRecord.borrowed_at.desc()
    ).all()

    total_borrowings = len(borrow_records)

    active_borrowings = sum(
        1 for record in borrow_records
        if record.returned_at is None
    )

    returned_books = total_borrowings - active_borrowings

    return templates.TemplateResponse(
        name="admin/borrowings.html",
        request=request,
        context={
            "current_user": current_user,
            "borrow_records": borrow_records,
            "total_borrowings": total_borrowings,
            "active_borrowings": active_borrowings,
            "returned_books": returned_books
        }
    )