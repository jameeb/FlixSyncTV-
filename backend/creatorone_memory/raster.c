/* Draws a picture lifted onto its own depth mesh from a new camera. CPU only, no graphics card.
   Principle (from the GEAR paper, reimplemented from scratch): every new pixel asks geometry where it was in the
   remembered picture, faces that span a depth jump are dropped so surfaces never smear across an edge, and the
   z-buffer decides what hides what. */
#include <math.h>
#include <stdint.h>
#include <string.h>
static inline float mn(float a,float b){return a<b?a:b;} static inline float mx(float a,float b){return a>b?a:b;}
/* sx,sy,sz: projected vertex position and depth (gw*gh). ok: vertex usable. jump: max relative depth step in a face.
   zb: running depth buffer (w*h, set to 1e30). mapx,mapy: source pixel for each output pixel, -1 where empty.
   gs: source pixels per grid step. */
void raster(const float*sx,const float*sy,const float*sz,const float*d0,const uint8_t*ok,int gw,int gh,float gs,
            float jump,int w,int h,float*zb,float*mapx,float*mapy,uint8_t*owner,uint8_t id){
  for(int j=0;j<gh-1;j++)for(int i=0;i<gw-1;i++){
    int q[4]={j*gw+i,j*gw+i+1,(j+1)*gw+i,(j+1)*gw+i+1};
    if(!(ok[q[0]]&&ok[q[1]]&&ok[q[2]]&&ok[q[3]]))continue;
    float lo=mn(mn(d0[q[0]],d0[q[1]]),mn(d0[q[2]],d0[q[3]])),hi=mx(mx(d0[q[0]],d0[q[1]]),mx(d0[q[2]],d0[q[3]]));
    if(hi-lo>jump*lo)continue;
    for(int t=0;t<2;t++){
      int a=t?q[1]:q[0],b=t?q[3]:q[1],c=q[2];
      if(sz[a]<=0||sz[b]<=0||sz[c]<=0)continue;
      float ax=sx[a],ay=sy[a],bx=sx[b],by=sy[b],cx=sx[c],cy=sy[c];
      float A=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax); if(A<=1e-6f)continue;          /* flipped = seen from behind */
      int x0=(int)ceilf(mn(ax,mn(bx,cx))-1e-3f),x1=(int)floorf(mx(ax,mx(bx,cx))+1e-3f);
      int y0=(int)ceilf(mn(ay,mn(by,cy))-1e-3f),y1=(int)floorf(mx(ay,mx(by,cy))+1e-3f);
      if(x0<0)x0=0; if(y0<0)y0=0; if(x1>w-1)x1=w-1; if(y1>h-1)y1=h-1;
      float ia=1/sz[a],ib=1/sz[b],ic=1/sz[c],inv=1/A;
      float ua=(a%gw)*gs,va=(a/gw)*gs,ub=(b%gw)*gs,vb=(b/gw)*gs,uc=(c%gw)*gs,vc=(c/gw)*gs;
      for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
        float wb=((x-ax)*(cy-ay)-(y-ay)*(cx-ax))*inv, wc=((bx-ax)*(y-ay)-(by-ay)*(x-ax))*inv, wa=1-wb-wc;
        if(wa<-1e-3f||wb<-1e-3f||wc<-1e-3f)continue;
        float iz=wa*ia+wb*ib+wc*ic,z=1/iz; int p=y*w+x;
        if(z<zb[p]){zb[p]=z;mapx[p]=(wa*ia*ua+wb*ib*ub+wc*ic*uc)*z;mapy[p]=(wa*ia*va+wb*ib*vb+wc*ic*vc)*z;owner[p]=id;}
      }}}
}

/* Exemplar texture fill, onion order: hole pixels nearest the known area first; each copies from the best matching
   known patch found by neighbour propagation + random search. im: w*h*3, m: 1 = hole. */
#include <stdlib.h>
static uint32_t rs=2463534242u; static inline uint32_t rnd(void){rs^=rs<<13;rs^=rs>>17;rs^=rs<<5;return rs;}
void texture(uint8_t*im,uint8_t*m,int w,int h,int r){
  int n=w*h; int*src=malloc(n*sizeof(int)),*list=malloc(n*sizeof(int)); uint8_t*bad=calloc(n,1);
  for(int i=0;i<n;i++)src[i]=-1;
  for(int y=0;y<h;y++)for(int x=0;x<w;x++){ if(x<r||y<r||x>=w-r||y>=h-r){bad[y*w+x]=1;continue;}   /* source patch must be all known */
    for(int j=-r;j<=r&&!bad[y*w+x];j+=2)for(int i=-r;i<=r;i+=2)if(m[(y+j)*w+x+i]){bad[y*w+x]=1;break;} }
  uint8_t*o=malloc(n);memcpy(o,m,n); rs=2463534242u;
  for(;;){ int c=0;
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){int p=y*w+x; if(m[p]&&((x&&!m[p-1])||(x<w-1&&!m[p+1])||(y&&!m[p-w])||(y<h-1&&!m[p+w])))list[c++]=p;}
    if(!c)break;
    for(int k=0;k<c;k++){int p=list[k],x=p%w,y=p/w; float best=1e30f;int bs=-1;
      #define TRY(X,Y) do{int X_=(X),Y_=(Y); if(X_>=0&&Y_>=0&&X_<w&&Y_<h&&!bad[Y_*w+X_]){float e=0;int cn=0; \
        for(int j=-r;j<=r&&e<best*200;j+=1)for(int i=-r;i<=r;i+=1){int a=x+i,b=y+j; if(a<0||b<0||a>=w||b>=h)continue; int q=b*w+a; if(m[q])continue; \
          uint8_t*u=im+3*q,*v=im+3*((Y_+j)*w+X_+i); float g=o[q]?0.5f:1.f; int d0=u[0]-v[0],d1=u[1]-v[1],d2=u[2]-v[2]; e+=g*(d0*d0+d1*d1+d2*d2);cn++;} \
        if(cn){e/=cn; float dx=X_-x,dy=Y_-y; e+=0.004f*(dx*dx+dy*dy)*0.25f; if(e<best){best=e;bs=Y_*w+X_;}}}}while(0)
      for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){int a=x+i,b=y+j; if(a<0||b<0||a>=w||b>=h)continue; int s=src[b*w+a]; if(s>=0)TRY(s%w-i,s/w-j);}
      for(int t=0;t<60;t++){int R=t<30?60:160; TRY(x+(int)(rnd()%(2*R+1))-R,y+(int)(rnd()%(2*R+1))-R);}
      if(bs>=0)for(int t=8;t;t/=2)for(int q=0;q<4;q++)TRY(bs%w+(int)(rnd()%(2*t+1))-t,bs/w+(int)(rnd()%(2*t+1))-t);
      if(bs>=0){memcpy(im+3*p,im+3*bs,3);} src[p]=bs; }
    for(int k=0;k<c;k++)m[list[k]]=0; }
  free(src);free(list);free(bad);free(o);
}
/* Colour-guided median of an 8-bit depth inside `band`: each edge pixel joins the surface whose colour it has. */
void snap(const uint8_t*rgb,const uint8_t*q,const uint8_t*band,int w,int h,int r,float sigma,uint8_t*out){
  float lut[766]; for(int i=0;i<766;i++)lut[i]=expf(-(float)i*i/(2*9*sigma*sigma));
  for(int y=0;y<h;y++)for(int x=0;x<w;x++){int p=y*w+x; out[p]=q[p]; if(!band[p])continue;
    float H[256]={0},tot=0; const uint8_t*c=rgb+3*p;
    for(int j=-r;j<=r;j++){int b=y+j; if(b<0||b>=h)continue; for(int i=-r;i<=r;i++){int a=x+i; if(a<0||a>=w)continue; int s=b*w+a; const uint8_t*d=rgb+3*s;
      float g=lut[abs(c[0]-d[0])+abs(c[1]-d[1])+abs(c[2]-d[2])]; H[q[s]]+=g;tot+=g;}}
    float acc=0;int k=0; for(;k<255;k++){acc+=H[k]; if(acc>=tot*0.5f)break;} out[p]=(uint8_t)k; }
}
