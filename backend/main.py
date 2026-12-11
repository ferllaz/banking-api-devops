from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from datetime import datetime
from backend import models, schemas
from backend.database import Base, engine, get_db

Base.metadata.create_all(bind = engine)
app = FastAPI(title="Banking API")
@app.get("/health")
def health_check():
    return {"status": "ok"}

app.add_middleware(
    CORSMiddleware,
    allow_origins = ["*"],
    allow_credentials = True,
    allow_methods = ["*"],
    allow_headers = ["*"]
)

@app.post("/api/users")
def create_user(user: schemas.UserCreate, db:Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.username == user.username).first()
    if db_user:
        return db_user
    new_user = models.User(username=user.username, balance = 5000.0)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@app.get("/api/user/{user_id}")
def get_user(user_id: int, db:Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code = 404, detail = "user not found")
    return user

@app.post("/api/deposit")
def deposit(data: schemas.TransactionCreate, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail = "user not found")
    user.balance += data.amount
    tx = models.Transaction(user_id =user.id, type = "add amount", amount = data.amount)
    db.add(tx)
    db.commit()
    return {"message": "Success", "new_balance": user.balance}

@app.post("/api/withdraw")
def withdraw(data: schemas.TransactionCreate, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail = "user not found")
    if user.balance < data.amount:
        raise HTTPException(status_code=404, detail="u haven't money")
    user.balance -= data.amount
    tx = models.Transaction(user_id = user.id, type = "withdraw", amount = data.amount)
    db.add(tx)
    db.commit()
    return {"message": "Success", "new_balance": user.balance}

@app.get("/api/transactions/{user_id}")
def get_Transactions(user_id: int, db: Session = Depends(get_db)):
    txs = db.query(models.Transaction).filter(models.Transaction.user_id == user_id).all()
    return txs

@app.delete("/api/delete/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail=("User not found"))
    db.query(models.Transaction).filter(models.Transaction.user_id == user_id).delete()
    db.delete(user)
    db.commit()

@app.put("/api/update_balance/{user_id}")
def update_balance(user_id:int, new_balance:float, db:Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail=("User not found"))
    if new_balance < 0:
        raise HTTPException(status_code=404, detail=("Balance not found"))
    user.balance = new_balance
    db.commit()
    db.refresh(user)
    return {"message": "Success","user_id": user_id, "new_balance": new_balance}


@app.get("/api/users")
def get_all_users(db:Session = Depends(get_db)):
    users = db.query(models.User).all()
    return users
