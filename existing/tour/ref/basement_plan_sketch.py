import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Arc, FancyBboxPatch
T=0.333
def R(ax,x0,y0,x1,y1,fc,ec='none',lw=0,z=1,ls='-'): ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fc=fc,ec=ec,lw=lw,zorder=z,ls=ls))
def wall(ax,x0,y0,x1,y1): R(ax,x0,y0,x1,y1,'#3c4048',z=5)
def fx(ax,x0,y0,x1,y1,label='',fs=7,fc='#ffffff',ec='#222',lw=1.0,z=6,col='#111',rot=0,ls='-'):
    R(ax,x0,y0,x1,y1,fc,ec,lw,z=z,ls=ls)
    if label: ax.text((x0+x1)/2,(y0+y1)/2,label,ha='center',va='center',fontsize=fs,zorder=z+3,color=col,rotation=rot)
def txt(ax,x,y,s,fs=8,col='#333',w='normal',ha='center',z=12): ax.text(x,y,s,ha=ha,va='center',fontsize=fs,color=col,weight=w,zorder=z)
def dim(ax,xa,ya,xb,yb,label,dy=0.55,col='#a33'):
    ax.annotate('',xy=(xb,yb),xytext=(xa,ya),arrowprops=dict(arrowstyle='<->',color=col,lw=1.1),zorder=11)
    ax.text((xa+xb)/2,(ya+yb)/2+dy,label,ha='center',va='center',fontsize=7.5,color=col,zorder=12,bbox=dict(fc='white',ec='none',alpha=.8,pad=.5))
def leaf(ax,hx,hy,ex,ey,col='#555',ls='-'): ax.plot([hx,ex],[hy,ey],color=col,lw=2.6,solid_capstyle='butt',zorder=10,ls=ls)
def arc(ax,hx,hy,r,a0,a1,col='#555'): ax.add_patch(Arc((hx,hy),2*r,2*r,theta1=a0,theta2=a1,ec=col,lw=.9,ls='--',zorder=10))

fig,ax=plt.subplots(figsize=(16,9.6))
bx=23.1; wx0=bx-T
# ---- floors
R(ax,T,14.793,12.398,29.617,'#efe8d8',z=1)                       # living / kitchen
R(ax,12.732,14.793,wx0,23.998,'#dbe7d2',z=1)                      # storage, one rectangle
R(ax,bx,14.793,30.607,19.778,'#dde9ee',z=1)                       # bath
R(ax,12.732,24.332,30.607,29.617,'#f0e6e0',z=1); R(ax,bx,20.112,30.607,24.332,'#f0e6e0',z=1)  # bedroom (L)
R(ax,12.732,23.998,wx0,24.332,'#f0e6e0',z=1)
# ---- walls
wall(ax,0,14.46,30.94,14.793); wall(ax,0,29.617,30.94,29.95); wall(ax,0,14.46,T,29.95); wall(ax,30.607,14.46,30.94,29.95)
for a,b in ((14.793,18.0),(20.8,25.3),(27.7,29.617)): wall(ax,12.398,a,12.732,b)
wall(ax,wx0,14.793,bx,24.332)                                     # storage east wall = bath west wall
wall(ax,12.732,23.998,bx,24.332)                                   # storage south wall
wall(ax,bx,19.778,23.2,20.112); wall(ax,25.6,19.778,30.607,20.112) # bath south wall, door gap 23.2-25.6
R(ax,0.4,29.617,3.3,29.95,'#f4f1ea',z=6)                           # entry opening
# ---- kitchen run (north wall; sheet has north DOWN): fridge 30, range 30, drawer base 24, sink base 36, W/D 24
fx(ax,9.898,14.793,12.398,17.4,'fridge\n30 in.\ntop-freezer',6.5)
fx(ax,7.398,14.793,9.898,16.78,'',6.5)
txt(ax,8.65,16.32,'range 30 in.',6,'#111',z=13)
fx(ax,7.55,14.85,9.75,15.75,'',ec='#1f6fb2',ls='--',lw=1,z=7,fc='none'); txt(ax,8.65,15.3,'microwave above',5,'#1f6fb2',z=13)
fx(ax,5.398,14.793,7.398,16.78,'3 drawers\n24 in.',6)
fx(ax,2.398,14.793,5.398,16.78,'sink base\n36 in.',6.5)
fx(ax,0.4,14.793,2.398,16.78,'washer/\ndryer 24 in.',5.8,'#fff3cf')
# ---- living furniture
R(ax,2.2,20.5,9.4,26.5,'#e6e0d6',ec='#bbb',lw=.8,z=2); txt(ax,3.3,26.0,'rug',6.5,'#888')
fx(ax,0.34,21.5,1.2,25.0,'TV',6.5,'#2a2a2a',col='white')
fx(ax,3.0,22.4,4.5,25.1,'coffee\ntable',6)
fx(ax,5.9,20.5,8.9,26.4,'',fc='#cfd3d6'); fx(ax,8.35,20.5,8.9,26.4,'',fc='#a9aeb2',lw=.6); txt(ax,7.1,23.45,'sofa',7.5)
fx(ax,10.4,28.2,11.8,29.5,'plant',6,'#d8e8d0')
R(ax,4.35,26.6,6.85,29.617,'none',ec='#c0392b',lw=1,z=4,ls='--'); fx(ax,4.95,29.1,6.25,29.617,'',fc='#c0392b',ec='#c0392b',z=6)
txt(ax,5.6,27.5,'panel\nclearance',5.8,'#c0392b')
# ---- bath
fx(ax,bx,14.793,bx+2.5,16.53,'vanity',6.5); fx(ax,bx+3.0,14.793,bx+4.5,17.08,'WC',6.5); fx(ax,28.107,14.793,30.607,19.778,'tub',7)
# ---- storage
for (a,b,c,d) in ((13.0,14.9,17.6,15.8),(17.9,14.9,22.3,15.8),(13.0,23.0,22.3,23.9)): fx(ax,a,b,c,d,'shelving',6,'#d8d2c4')
fx(ax,13.4,21.1,15.0,22.8,'crate',6,'#d7b98c')
fx(ax,21.2,17.2,22.5,19.6,'DH-1',6,'#cfe3f5'); fx(ax,22.0,16.2,22.5,16.6,'',fc='#888',z=6); txt(ax,21.5,16.4,'FD-B',5.5,'#555')
# ---- bedroom
R(ax,22.5,22.3,29.0,29.0,'#e6e0d6',ec='#bbb',lw=.8,z=2)
fx(ax,25.61,22.95,30.61,29.62,'bed  5 x 6.7 ft',7,'#f7f4ee'); fx(ax,26.3,28.4,27.9,29.4,'',fc='#ffffff',lw=.6); fx(ax,28.3,28.4,29.9,29.4,'',fc='#ffffff',lw=.6)
fx(ax,23.9,28.1,25.4,29.55,'night\nstand',5.5); fx(ax,14.0,28.2,18.2,29.55,'dresser',6.5)
# ---- doors (every interior door open; the entry closed)
leaf(ax,23.2,19.945,23.2,17.545,'#1e8449'); arc(ax,23.2,19.945,2.4,270,360,'#1e8449')       # bath door, leaf flat on the bath wall
leaf(ax,12.565,18.0,15.365,18.0); arc(ax,12.565,18.0,2.8,0,90)                               # storage door open
leaf(ax,12.565,25.3,14.965,25.3); arc(ax,12.565,25.3,2.4,0,90)                               # bedroom door open
leaf(ax,0.4,29.78,3.3,29.78,'#222'); arc(ax,0.4,29.78,2.9,270,360)                           # entry: closed
txt(ax,1.85,30.45,'main entrance (closed)',7,'#444'); txt(ax,2.2,28.6,'',6)
# ---- room labels and sizes
txt(ax,6.4,18.4,"LIVING / KITCHEN",10.5,'#333','bold'); txt(ax,6.4,17.7,"12'-1\" x 14'-10\"   179 sf",8)
txt(ax,17.8,20.2,"STORAGE",10.5,'#333','bold'); txt(ax,17.8,19.5,"10'-0\" x 9'-2\"   92 sf  (was 66)",8,'#1e5b2a')
txt(ax,27.0,13.7,"BATH   7'-6\" x 5'-0\"",9,'#333','bold')
txt(ax,19.0,27.0,"BEDROOM  about 126 sf (was 138)",9,'#333','bold')
# ---- space checks
dim(ax,4.5,21.4,5.9,21.4,'1.4 ft'); dim(ax,1.2,23.6,3.0,23.6,'1.8 ft'); dim(ax,8.9,23.4,12.398,23.4,'3.5 ft behind sofa')
dim(ax,bx,21.4,25.61,21.4,'2.5 ft')
# ---- north arrow (north is DOWN the sheet)
ax.annotate('',xy=(32.0,14.6),xytext=(32.0,17.6),arrowprops=dict(arrowstyle='-|>',color='#222',lw=1.6)); txt(ax,32.0,14.0,'N',9,'#222','bold')
txt(ax,0.4,13.7,'Dashed arcs: door swings (every interior door open, the entrance closed). Red arrows: clear floor. Blue dashed: microwave over the range.',7.5,'#444',ha='left')
ax.set_xlim(-1.0,33.0); ax.set_ylim(13.2,31.2); ax.set_aspect('equal'); ax.axis('off')
ax.set_title('441 Baird basement: proposed, with furniture (drawn like sheet D-101: north is down)',fontsize=13,weight='bold',loc='left',pad=8)
plt.subplots_adjust(left=.01,right=.99,top=.95,bottom=.01)
plt.savefig('basement_proposed_furnished.png',dpi=115)
