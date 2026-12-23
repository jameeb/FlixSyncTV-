#include <math.h>
#include <stdlib.h>
typedef unsigned char u8;
/* textured triangles, premultiplied result, over a float RGBA canvas */
void tris(float*C,int H,int W,const u8*T,int th,int tw,const float*p,const float*uv,const int*ix,int n,float gain){
 for(int t=0;t<n;t++){const int*q=ix+3*t;float x0=p[2*q[0]],y0=p[2*q[0]+1],x1=p[2*q[1]],y1=p[2*q[1]+1],x2=p[2*q[2]],y2=p[2*q[2]+1];
  float A=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0);if(A<=1e-4f)continue; float ia=1/A;
  int ya=fmaxf(0,ceilf(fminf(y0,fminf(y1,y2)))),yb=fminf(H-1,floorf(fmaxf(y0,fmaxf(y1,y2)))),xa=fmaxf(0,ceilf(fminf(x0,fminf(x1,x2)))),xb=fminf(W-1,floorf(fmaxf(x0,fmaxf(x1,x2))));
  for(int y=ya;y<=yb;y++)for(int x=xa;x<=xb;x++){
   float a=((x1-x)*(y2-y)-(x2-x)*(y1-y)),b=((x2-x)*(y0-y)-(x0-x)*(y2-y)),c=A-a-b; if(a<0||b<0||c<0)continue; if((a==0&&(y1>y2||(y1==y2&&x1<x2)))||(b==0&&(y2>y0||(y2==y0&&x2<x0)))||(c==0&&(y0>y1||(y0==y1&&x0<x1))))continue;
   a*=ia;b*=ia;c*=ia; float u=a*uv[2*q[0]]+b*uv[2*q[1]]+c*uv[2*q[2]],v=a*uv[2*q[0]+1]+b*uv[2*q[1]+1]+c*uv[2*q[2]+1];
   int ui=u,vi=v;if(ui<0||vi<0||ui>=tw-1||vi>=th-1)continue;float fu=u-ui,fv=v-vi;const u8*s=T+4*(vi*tw+ui),*r=s+4*tw;float w[4]={(1-fu)*(1-fv),fu*(1-fv),(1-fu)*fv,fu*fv};
   float al=w[0]*s[3]+w[1]*s[7]+w[2]*r[3]+w[3]*r[7]; if(al<1)continue; float*o=C+4*(y*W+x);float k=al/255;
   for(int i=0;i<3;i++){float z=(w[0]*s[i]*s[3]+w[1]*s[i+4]*s[7]+w[2]*r[i]*r[3]+w[3]*r[i+4]*r[7])/255*gain;o[i]=o[i]*(1-k)+z;} o[3]=o[3]*(1-k)+k;}}}
/* ground: each row slides at its own speed and is blurred by it */
void ground(float*O,int H,int W,const float*T,int th,int tw,const float*row,const float*sc,const float*off,const float*bl,int y0){
 #pragma omp parallel for
 for(int y=y0;y<H;y++){int v=row[y];if(v<0)v=0;if(v>=th)v=th-1;const float*s=T+3*v*(long)tw;int n=fmaxf(1,fminf(24,bl[y]/3));
  for(int x=0;x<W;x++){float a[3]={0,0,0};for(int i=0;i<n;i++){float u=(x-W/2)*sc[y]+off[y]+((i+.5f)/n-.5f)*bl[y]*sc[y];u=fmodf(u,tw);if(u<0)u+=tw;int k=u;float f=u-k;int k2=k+1<tw?k+1:0;for(int c=0;c<3;c++)a[c]+=s[3*k+c]*(1-f)+s[3*k2+c]*f;}float*o=O+3*(y*W+x);for(int c=0;c<3;c++)o[c]=a[c]/n;}}}
