"""The farmhouse's rooms: walls, floors, ceiling and lights, written into interiors/farmhouse.json. An example to start from.

usage, from the repo's folder: python3 examples/farmhouse_rooms.py        takes out the furniture: put it back from its save

Coordinates are from the interior's origin, its floor at 0. A wall piece has bare studs over the top 12 % of its height, so
walls are made that much higher than the ceiling.
"""
import json, os, sys
sys.path.insert(0, os.getcwd())
import interior_files
P='interiors/farmhouse.json'; L=json.load(open(P)); O=L['origin']
p=lambda x,y,z:[round(o+v,4) for o,v in zip(O,(x,y,z))]
X0,X1,Y0,Y1,H=-7.45,3.7,-3.65,3.55,2.66; T=.106; S=.70710678
COVERED=.8835            # share of a wall piece's height under plasterboard; bare studs above it, hidden over the ceiling
HW=round(H/COVERED+.02,3)
WALL='prefab_am_wall_partition_04c'
E,N=[0,0,0,1],[0,0,S,S]; items=[]
def add(model,x,y,z,rot=E,**k): items.append(dict(model=model,position=p(x,y,z),rotation=rot,**k))
def wall(a,b,at,along,low=0,high=HW):
    """From a to b along x or y, its middle at the other coordinate."""
    m=(a+b)/2; x,y=(m,at) if along=='x' else (at,m)
    add(WALL,x,y,low,E if along=='x' else N,stretch=[round((b-a)/6,5),1,round((high-low)/3.6,5)])
DOOR,TOP=1.22,2.26; LINTEL=round((H-TOP)/COVERED+.02,3)
def wall_with_door(a,b,at,along,middle,frame=True):
    l,r=middle-DOOR/2,middle+DOOR/2; wall(a,l,at,along); wall(r,b,at,along); wall(l,r,at,along,TOP,TOP+LINTEL)
    if frame: add('mint_doorframe_1m1_01a',*((middle,at) if along=='x' else (at,middle)),0,E if along=='x' else N)
# outer walls
wall(X0-2*T,X1+2*T,Y1+T,'x'); wall(Y0,Y1,X0-T,'y'); wall(Y0,Y1,X1+T,'y'); wall_with_door(X0-2*T,X1+2*T,Y0-T,'x',-.05,frame=False)
# inner walls: west block | living room; bedroom | bathroom and office; bathroom | office
WX,WY,BX=-2.65,.55,-5.11
l1,r1,l2,r2=-1.2-DOOR/2,-1.2+DOOR/2,2.1-DOOR/2,2.1+DOOR/2
wall(Y0,l1,WX,'y'); wall(r1,l2,WX,'y'); wall(r2,Y1,WX,'y')
for a,b in ((l1,r1),(l2,r2)): wall(a,b,WX,'y',TOP,TOP+LINTEL); add('mint_doorframe_1m1_01a',WX,(a+b)/2,0,N)
wall_with_door(X0,WX-T,WY,'x',-6.3); wall(WY+T,Y1,BX,'y')
# ceiling: two sheets of the same, lying flat; the bare end of the south one is over the north one
for start,length,up in ((-3.75,3.78,.005),(0,3.7,0)): add(WALL,(X0+X1)/2,start,H+T+up,[-S,0,0,S],stretch=[round((X1-X0+.42)/6,5),1,round((length/COVERED)/3.6,5)])
# floors, the lower ones running on under the upper ones; concrete below for what they leave open
for a,x in enumerate((-7.66,-3.7,-.2)):
    for b,y in enumerate((-1.94,1.57)): add('prefab_sqr_concretewall_square',x,y,-.154-.002*(2*a+b),[0,S,0,S])
add('int_pot1b_floor_carpet',-2.75,-1.62,.003); add('int_pot1b_floor_carpet',-2.75,2.1,.004)
add('int_man_7_roomtv_floor_wood_01',-.7,.1,.007,N); add('int_man_7_roomtv_floor_wood_01',1.85,.1,.009,N); add('int_hse_2_gfa_bathroom_floor',-3.88,1.76,.008,N)
# light
for x,y in ((.6,-1.8),(.6,1.9),(2.6,1.9),(-5.1,-1.5),(-3.9,2.1),(-6.3,2.1)): add('prop_am_light_flush_bowl_02a',x,y,H-.01)
# the outer door and its frame, as they were
add('mint_doorframe_1m1_01a',-.05,-3.97,.03); add('prop_am_door_res_07a_l',.5,-3.97,.03,[0,0,1,0],outside=True,door=True)
L['rooms']=[dict(low=p(X0,Y0,0),high=p(X1,Y1,H))]; L['items']=items
open(P,'w').write(interior_files.text_of(L)); print(len(items),'items')
