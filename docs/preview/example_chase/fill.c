#include <stdlib.h>
#include <string.h>
#include <math.h>
#define R 4
static unsigned s=7; static inline unsigned rn(){s^=s<<13;s^=s>>17;s^=s<<5;return s;}
/* one level: im float HxWx3, hole u8; em rounds of patchmatch + vote */
void fill(float*im,const unsigned char*h,int H,int W,int em,int*nx,int*ny,int seeded){
 int N=H*W; unsigned char*ok=calloc(N,1),*need=calloc(N,1); float*c=malloc(N*4); int*L=malloc(N*4),nl=0;
 for(int y=R;y<H-R;y++)for(int x=R;x<W-R;x++){int b=0;for(int j=-R;j<=R&&!b;j++)for(int i=-R;i<=R;i++)if(h[(y+j)*W+x+i]){b=1;break;}ok[y*W+x]=!b;need[y*W+x]=b;if(!b)L[nl++]=y*W+x;}
 float*A=malloc(N*12),*Q=malloc(N*4);
#define D(y,x,v,u) ({float d_=0;for(int j=-R;j<=R;j++){float*p=im+3*(((y)+j)*W+(x)-R),*q=im+3*(((v)+j)*W+(u)-R);for(int i=0;i<3*(2*R+1);i++){float t=p[i]-q[i];d_+=t*t;}}d_;})
 for(int y=R;y<H-R;y++)for(int x=R;x<W-R;x++){int k=y*W+x;if(!need[k])continue;if(!seeded||ny[k]<R||nx[k]<R||ny[k]>=H-R||nx[k]>=W-R||!ok[ny[k]*W+nx[k]]){int l=L[rn()%nl];ny[k]=l/W;nx[k]=l%W;}}
 for(int e=0;e<em;e++){
  for(int y=R;y<H-R;y++)for(int x=R;x<W-R;x++){int k=y*W+x;if(need[k])c[k]=D(y,x,ny[k],nx[k]);}
  for(int it=0;it<4;it++){int st=it&1?-1:1;
   for(int a=0;a<H-2*R;a++)for(int b=0;b<W-2*R;b++){int y=st>0?R+a:H-R-1-a,x=st>0?R+b:W-R-1-b,k=y*W+x;if(!need[k])continue;
    int cy[8],cx[8],n=0;int ks[2]={k-st,k-st*W};
    if(x-st>=R&&x-st<W-R&&need[ks[0]]){cy[n]=ny[ks[0]];cx[n++]=nx[ks[0]]+st;}
    if(y-st>=R&&y-st<H-R&&need[ks[1]]){cy[n]=ny[ks[1]]+st;cx[n++]=nx[ks[1]];}
    for(int r=W/3;r>1&&n<8;r/=3){cy[n]=ny[k]+(int)(rn()%(2*r+1))-r;cx[n++]=nx[k]+(int)(rn()%(2*r+1))-r;}
    for(int i=0;i<n;i++){int v=cy[i],u=cx[i];if(v<R||u<R||v>=H-R||u>=W-R||!ok[v*W+u])continue;float d=D(y,x,v,u);if(d<c[k]){c[k]=d;ny[k]=v;nx[k]=u;}}}}
  memset(A,0,N*12);memset(Q,0,N*4);
  for(int y=R;y<H-R;y++)for(int x=R;x<W-R;x++){int k=y*W+x;if(!need[k])continue;float w=1/(1e-3f+c[k]*c[k]);for(int j=-R;j<=R;j++)for(int i=-R;i<=R;i++){int t=k+j*W+i;if(!h[t])continue;float*q=im+3*((ny[k]+j)*W+nx[k]+i);float g=w*exp(-(i*i+j*j)/8.);A[3*t]+=g*q[0];A[3*t+1]+=g*q[1];A[3*t+2]+=g*q[2];Q[t]+=g;}}
  for(int k=0;k<N;k++)if(h[k]&&Q[k]>0)for(int i=0;i<3;i++)im[3*k+i]=A[3*k+i]/Q[k];}
 free(ok);free(need);free(c);free(L);free(A);free(Q);}
