from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import create_engine, Column, Integer, String, Date, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext
from jose import jwt, JWTError
from datetime import date, datetime, timedelta, timezone
import os
DATABASE_URL=os.getenv("DATABASE_URL","sqlite:///./expense.db")
engine=create_engine(DATABASE_URL, connect_args={"check_same_thread":False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal=sessionmaker(bind=engine,autoflush=False)
Base=declarative_base()
class User(Base):
    __tablename__="users"; id=Column(Integer,primary_key=True); email=Column(String,unique=True,index=True); password_hash=Column(String); default_currency=Column(String,default="INR")
class Transaction(Base):
    __tablename__="transactions"; id=Column(Integer,primary_key=True); user_id=Column(Integer,ForeignKey("users.id"),index=True); category=Column(String); amount_minor=Column(Integer); currency=Column(String,default="INR"); tx_date=Column(Date,default=date.today); note=Column(String,default="")
Base.metadata.create_all(engine)
pwd=CryptContext(schemes=["bcrypt"],deprecated="auto"); oauth=OAuth2PasswordBearer(tokenUrl="/auth/login")
SECRET=os.getenv("SECRET_KEY","dev-secret-change-me")
app=FastAPI(title="Expense Tracker API")
def db():
    s=SessionLocal()
    try: yield s
    finally: s.close()
class Register(BaseModel): email:EmailStr; password:str; default_currency:str="INR"
class TxIn(BaseModel): category:str; amount_minor:int; currency:str="INR"; tx_date:date=date.today(); note:str=""
def current(token:str=Depends(oauth),s:Session=Depends(db)):
    try: uid=int(jwt.decode(token,SECRET,algorithms=["HS256"])["sub"])
    except Exception: raise HTTPException(401,"invalid token")
    u=s.get(User,uid)
    if not u: raise HTTPException(401,"invalid user")
    return u
@app.get("/health")
def health(): return {"status":"ok"}
@app.post("/auth/register",status_code=201)
def register(data:Register,s:Session=Depends(db)):
    if s.query(User).filter_by(email=data.email).first(): raise HTTPException(400,"email exists")
    u=User(email=data.email,password_hash=pwd.hash(data.password),default_currency=data.default_currency); s.add(u); s.commit(); return {"id":u.id,"email":u.email}
@app.post("/auth/login")
def login(form:OAuth2PasswordRequestForm=Depends(),s:Session=Depends(db)):
    u=s.query(User).filter_by(email=form.username).first()
    if not u or not pwd.verify(form.password,u.password_hash): raise HTTPException(401,"bad credentials")
    token=jwt.encode({"sub":str(u.id),"exp":datetime.now(timezone.utc)+timedelta(hours=12)},SECRET,algorithm="HS256")
    return {"access_token":token,"token_type":"bearer"}
@app.get("/transactions")
def list_tx(u:User=Depends(current),s:Session=Depends(db)):
    rows=s.query(Transaction).filter_by(user_id=u.id).order_by(Transaction.tx_date.desc()).all()
    return [{"id":r.id,"category":r.category,"amount_minor":r.amount_minor,"currency":r.currency,"tx_date":str(r.tx_date),"note":r.note} for r in rows]
@app.post("/transactions",status_code=201)
def create_tx(data:TxIn,u:User=Depends(current),s:Session=Depends(db)):
    r=Transaction(user_id=u.id,**data.model_dump()); s.add(r); s.commit(); s.refresh(r); return {"id":r.id}
@app.delete("/transactions/{tx_id}")
def delete_tx(tx_id:int,u:User=Depends(current),s:Session=Depends(db)):
    r=s.query(Transaction).filter_by(id=tx_id,user_id=u.id).first()
    if not r: raise HTTPException(404,"not found")
    s.delete(r); s.commit(); return {"deleted":tx_id}
@app.get("/analytics/summary")
def summary(u:User=Depends(current),s:Session=Depends(db)):
    rows=s.query(Transaction).filter_by(user_id=u.id).all(); out={}
    for r in rows: out[r.category]=out.get(r.category,0)+r.amount_minor
    return out
