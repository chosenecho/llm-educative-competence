import sqlite3,json
p='/opt/ka-library-data/a915478c6ba57b4b5da44c4e20feb93597f2476057cb4d27be8b59a0db263354/index.sqlite'
c=sqlite3.connect(p)
for n in [10,30,60,90,110]:
 r=c.execute('select text from pages where page=?',(n,)).fetchone()
 if r:print('PAGE',n,r[0][:2500])
