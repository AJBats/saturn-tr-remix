// viewfaces FACES CAMS OUT (tools/viewfaces.py): for each box and face, how many pixels of the face show from the
// box's cameras, in all. A camera sees all round, six sides of 512 x 512: the frame's own size of a pixel.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <immintrin.h>
int __stdcall SetProcessInformation(void*,int,void*,unsigned);void*__stdcall GetCurrentProcess(void);
#define N 512
#define T 8     // a tile's side: one whose every pixel is nearer than a triangle there isn't drawn
// What is nearer hides nothing: the game cuts a wall off at its near plane, 80 units along the view (114 to a corner
// of the frame), and draws one that comes nearer in pieces, so past a wall right by the camera the rooms behind show.
#ifndef CUT
#define CUT 256.f
#endif
#define EDGE 1.1f
#define ON -1e-4f       // a pixel's middle on an edge is in the faces on both sides
// solid: 1 hides others, 0 is only looked for; and + 2 * a group's number (from 1), a thing's own faces: they hide
// one another alone, and are looked for behind all the solid ones
typedef struct{int n,solid;float p[4][3];float nn[3];}F;
typedef struct{float near;int face,m;float p[12][3];}G;     // a face on a side: x, y in pixels, 1/z
static float zb[N*N]__attribute__((aligned(32))),far[N/T*N/T];static int ib[N*N]__attribute__((aligned(32)));
static float zb0[N*N],far0[N/T*N/T];
static int order(const void*a,const void*b){const G*p=*(G**)a,*q=*(G**)b;return p->near<q->near?1:p->near>q->near?-1:p->face-q->face;}
static int draw(const G*g,int solid){int some=0;
 for(int j=1;j+1<g->m;j++){const float*A=g->p[0],*B=g->p[j],*D=g->p[j+1];
  const float a0=A[0],a1=A[1],a2=A[2],b0=B[0],b1=B[1],b2=B[2],d0=D[0],d1=D[1],d2=D[2];
  const float ar=(b0-a0)*(d1-a1)-(b1-a1)*(d0-a0);if(fabsf(ar)<1e-6)continue;
  int x0=fmaxf(0,floorf(fminf(a0,fminf(b0,d0)))),x1=fminf(N-1,ceilf(fmaxf(a0,fmaxf(b0,d0))));
  int y0=fmaxf(0,floorf(fminf(a1,fminf(b1,d1)))),y1=fminf(N-1,ceilf(fmaxf(a1,fmaxf(b1,d1))));
  // l1, l2 and 1/z as planes over the screen, for the tiles alone
  double i=1./ar,ux=((double)d1-a1)*i,uy=-((double)d0-a0)*i,vx=-((double)b1-a1)*i,vy=((double)b0-a0)*i;
  double zx=ux*(b2-a2)+vx*(d2-a2),zy=uy*(b2-a2)+vy*(d2-a2);
  float top=fmaxf(a2,fmaxf(b2,d2));
  for(int ty=y0/T;ty<=y1/T;ty++)for(int tx=x0/T;tx<=x1/T;tx++){
   double cx=tx*T+T/2.-a0,cy=ty*T+T/2.-a1,h=T/2.;
   double u=ux*cx+uy*cy,v=vx*cx+vy*cy,eu=h*(fabs(ux)+fabs(uy)),ev=h*(fabs(vx)+fabs(vy)),ew=h*(fabs(ux+vx)+fabs(uy+vy));
   if(u+eu<-.001||v+ev<-.001||u+v-ew>1.001)continue;
   double z=a2+zx*cx+zy*cy+h*(fabs(zx)+fabs(zy));if(z>top)z=top;
   float*t=far+ty*(N/T)+tx;if(z*1.0001<*t)continue;
   // the planes from the tile's corner on, a row of eight pixels at a time
   const double kx=tx*T+.5-a0,ky=ty*T+.5-a1;
   const __m256 step=_mm256_setr_ps(0,1,2,3,4,5,6,7),on=_mm256_set1_ps(ON),off=_mm256_set1_ps(1-ON),tie=_mm256_set1_ps(1.0002f);
   const __m256 U=_mm256_fmadd_ps(step,_mm256_set1_ps(ux),_mm256_set1_ps(ux*kx+uy*ky)),Vv=_mm256_fmadd_ps(step,_mm256_set1_ps(vx),_mm256_set1_ps(vx*kx+vy*ky)),
    Z=_mm256_fmadd_ps(step,_mm256_set1_ps(zx),_mm256_set1_ps(a2+zx*kx+zy*ky));
   __m256 least=_mm256_set1_ps(1e30f);
   for(int y=0;y<T;y++){float*zr=zb+(ty*T+y)*N+tx*T;int*ir=ib+(ty*T+y)*N+tx*T;const __m256 r=_mm256_set1_ps(y);
    const __m256 l1=_mm256_fmadd_ps(r,_mm256_set1_ps(uy),U),l2=_mm256_fmadd_ps(r,_mm256_set1_ps(vy),Vv),zz=_mm256_fmadd_ps(r,_mm256_set1_ps(zy),Z),was=_mm256_load_ps(zr);
    const __m256 in=_mm256_and_ps(_mm256_and_ps(_mm256_cmp_ps(l1,on,_CMP_GE_OQ),_mm256_cmp_ps(l2,on,_CMP_GE_OQ)),
     _mm256_and_ps(_mm256_cmp_ps(_mm256_add_ps(l1,l2),off,_CMP_LE_OQ),_mm256_cmp_ps(zz,_mm256_mul_ps(was,tie),_CMP_GT_OQ)));
    if(solid){const __m256 now=_mm256_blendv_ps(was,zz,in);_mm256_store_ps(zr,now);least=_mm256_min_ps(least,now);
     _mm256_maskstore_epi32(ir,_mm256_castps_si256(in),_mm256_set1_epi32(g->face));}
    else some+=__builtin_popcount(_mm256_movemask_ps(in));}
   if(solid){float l[8];_mm256_storeu_ps(l,least);float m=l[0];for(int k=1;k<8;k++)m=l[k]<m?l[k]:m;*t=m;}}}
 return some;}
int main(int c,char**v){
// a low priority, but not the slow cores alone, which Windows keeps such a program to
struct{unsigned v,control,state;}full={1,1,0};SetProcessInformation(GetCurrentProcess(),4,&full,sizeof full);
FILE*f=fopen(v[1],"rb");int nf;fread(&nf,4,1,f);F*F_=malloc(nf*sizeof(F));fread(F_,sizeof(F),nf,f);fclose(f);
f=fopen(v[2],"rb");int nc,nb;fread(&nc,4,1,f);fread(&nb,4,1,f);float*C=malloc(nc*12);fread(C,12,nc,f);int*O=malloc(nc*4);fread(O,4,nc,f);fclose(f);
long long*see=calloc((size_t)nf*nb,8);int*now=(int*)malloc(nf*4+4)+1,*to=malloc(nf*4);G*g=malloc(nf*sizeof(G)),**s=malloc(nf*sizeof(G*));
for(int k=0;k<nc;k++){float*o=C+3*k;long long*se=see+(size_t)nf*O[k];memset(now,0,nf*4);
 int nt=0;for(int i=0;i<nf;i++){F*q=F_+i;float w=0;for(int j=0;j<3;j++)w+=q->nn[j]*(o[j]-q->p[0][j]);if(w<0)to[nt++]=i;}
 for(int side=0;side<6;side++){int a=side/2,sg=side&1?-1:1,b=(a+1)%3,d=(a+2)%3,ng=0;
  memset(zb,0,sizeof zb);memset(far,0,sizeof far);memset(ib,-1,sizeof ib);
  for(int h=0;h<nt;h++){int i=to[h],out=31,all=0;F*q=F_+i;
   for(int j=0;j<q->n;j++){float*u=q->p[j],x=u[b]-o[b],y=u[d]-o[d],z=sg*(u[a]-o[a]),w=EDGE*z;
    int c=(z<CUT)|(w+x<0)<<1|(w-x<0)<<2|(w+y<0)<<3|(w-y<0)<<4;out&=c;all|=c;}
   if(out)continue;
   // clip to z >= CUT and a little outside the side's edges, where a pixel's place is still exact, and project
   G*e=g+ng;float(*P)[3]=e->p,Q[2][12][3],(*A)[3]=Q[0],(*B)[3]=Q[1];int m=q->n;
   for(int j=0;j<m;j++){float*u=q->p[j];A[j][0]=u[b]-o[b];A[j][1]=u[d]-o[d];A[j][2]=sg*(u[a]-o[a]);}
   for(int h=0;h<5&&m;h++){int n=0;if(!(all>>h&1))continue;
    #define IN(V) (h==0?V[2]-CUT:EDGE*V[2]+(h&1?1:-1)*V[(h-1)>>1])
    for(int j=0;j<m;j++){float*t=A[j],*u=A[(j+1)%m];float x=IN(t),y=IN(u);
     if(x>=0)memcpy(B[n++],t,12);
     // from the end inside, so that two faces with this edge cut it in the same place
     if((x>=0)!=(y>=0)){if(y>=0){float*w=t;t=u;u=w;float l=x;x=y;y=l;}float l=x/(x-y);for(int k=0;k<3;k++)B[n][k]=t[k]+l*(u[k]-t[k]);n++;}}
    m=n;float(*w)[3]=A;A=B;B=w;}
   memcpy(P,A,m*12);
   if(m<3)continue;
   float l=1e30f,r=-1e30f,t=1e30f,u=-1e30f;e->near=0;
   for(int j=0;j<m;j++){float iz=1/P[j][2];P[j][0]=(P[j][0]*iz+1)*N/2;P[j][1]=(P[j][1]*iz+1)*N/2;P[j][2]=iz;
    l=fminf(l,P[j][0]);r=fmaxf(r,P[j][0]);t=fminf(t,P[j][1]);u=fmaxf(u,P[j][1]);e->near=fmaxf(e->near,iz);}
   if(r<0||u<0||l>N||t>N)continue;
   e->m=m;e->face=i;s[ng++]=e;}
  // the nearest first, and what is seen through after all that hides it
  qsort(s,ng,sizeof(G*),order);
  for(int i=0;i<ng;i++)if(F_[s[i]->face].solid==1)draw(s[i],1);
  for(int i=0;i<ng;i++)if(!F_[s[i]->face].solid)now[s[i]->face]+=draw(s[i],0);
  for(int i=0;i<N*N;i+=8){const __m256i x=_mm256_load_si256((__m256i*)(ib+i)),e=_mm256_cmpeq_epi32(x,_mm256_set1_epi32(ib[i]));
   if(_mm256_movemask_epi8(e)==-1)now[ib[i]]+=8;else for(int k=0;k<8;k++)now[ib[i+k]]++;}
  // a group at a time, over the depths the solid faces left
  for(int i=0,had=0;i<ng;i++){int w=F_[s[i]->face].solid>>1;if(!w)continue;
   for(int j=0;j<i&&w;j++)if(F_[s[j]->face].solid>>1==w)w=0;
   if(!w)continue;
   if(!had++){memcpy(zb0,zb,sizeof zb);memcpy(far0,far,sizeof far);}else{memcpy(zb,zb0,sizeof zb);memcpy(far,far0,sizeof far);}
   memset(ib,-1,sizeof ib);
   for(int j=i;j<ng;j++)if(F_[s[j]->face].solid==2*w+1)draw(s[j],1);
   for(int j=i;j<ng;j++)if(F_[s[j]->face].solid==2*w)now[s[j]->face]+=draw(s[j],0);
   for(int k=0;k<N*N;k++)if(ib[k]>=0)now[ib[k]]++;}}
 // and a face that comes so near counts as seen
 for(int h=0;h<nt;h++){F*q=F_+to[h];float r=0;for(int j=0;j<3;j++){float a=1e30f,b=-1e30f;for(int k=0;k<q->n;k++){a=fminf(a,q->p[k][j]);b=fmaxf(b,q->p[k][j]);}
   float e=fmaxf(0,fmaxf(a-o[j],o[j]-b));r+=e*e;}if(r<4*CUT*CUT)now[to[h]]++;}
 for(int i=0;i<nf;i++)se[i]+=now[i];}
f=fopen(v[3],"wb");fwrite(see,8,(size_t)nf*nb,f);fclose(f);return 0;}
