from unittest.mock import patch
import lyrics_app as a
with patch.object(a.App,'make_tray'),patch.object(a,'load_cfg',return_value=a.DEFAULT_CFG.copy()):
 app=a.App()
r=app.root
app.state.update(playing=True,title="Bài hát thử nghiệm với một tiêu đề tương đối dài",artist="Nghệ sĩ",before="Một câu trước",line="Lời bài hát đang phát được tô sáng trên màn hình",after="Câu tiếp theo",position=75,duration=200)
app.render_state()
assert app.elapsed.get()=="1:15" and app.total.get()=="3:20" and app.card.ratio==.375
assert a.neighbours(["a","","b","c"],2)==("a","c")
assert a.neighbours(["a","b"],-1)==("","a")
def check(w):
 for c in w.winfo_children():
  if c.winfo_ismapped():
   if c.winfo_y()+c.winfo_height()>w.winfo_height()+2 or c.winfo_x()+c.winfo_width()>w.winfo_width()+2 or c.winfo_x()<-2 or c.winfo_y()<-2: raise AssertionError((c,c.winfo_geometry(),w.winfo_geometry()))
   check(c)
for size in ("560x680","480x535"):
 r.geometry(size+"+10+10")
 for i in range(4):
  app.book.select(i)
  r.update()
  while app.book.motion.pending is not None:
   r.update()
  print(size,i,app.book.winfo_geometry())
  check(r)
assert app.previous.get()=="Một câu trước" and app.following.get()=="Câu tiếp theo"
app.state.update(position=500)
app.render_state()
assert app.card.ratio==1
app.state.update(duration=0)
app.render_state()
assert app.card.ratio==0
app.state.update(playing=False)
app.render_state()
assert app.card.ratio==0 and not app.previous.get()
r.destroy()
print("UI OK")
