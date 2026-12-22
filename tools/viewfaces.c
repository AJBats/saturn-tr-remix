// viewfaces FACES CAMS OUT (tools/viewfaces.py): for each box and face, how many pixels of the face show from the
// box's cameras, in all. A camera sees all round, six sides of 512 x 512: the frame's own size of a pixel.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define N 512
// nearer than any wall a camera stands by: the game draws a wall it is close to all the way past the frame's edge
#define NEAR .5f
typedef struct{int n,solid;float p[4][3];float nn[3];}F;
static float zb[N*N];static int ib[N*N];
int main(int c,char**v){FILE*f=fopen(v[1],"rb");int nf;fread(&nf,4,1,f);F*F_=malloc(nf*sizeof(F));fread(F_,sizeof(F),nf,f);fclose(f);
f=fopen(v[2],"rb");int nc,nb;fread(&nc,4,1,f);fread(&nb,4,1,f);float*C=malloc(nc*12);fread(C,12,nc,f);int*G=malloc(nc*4);fread(G,4,nc,f);fclose(f);
long long*see=calloc((size_t)nf*nb,8);int*now=malloc(nf*4);
for(int k=0;k<nc;k++){float*o=C+3*k;long long*se=see+(size_t)nf*G[k];memset(now,0,nf*4);
 for(int s=0;s<6;s++){int a=s/2,sg=s&1?-1:1,b=(a+1)%3,d=(a+2)%3;
  for(int i=0;i<N*N;i++){zb[i]=0;ib[i]=-1;}
  for(int i=0;i<nf;i++){F*q=F_+i;float w=0;for(int j=0;j<3;j++)w+=q->nn[j]*(o[j]-q->p[0][j]);if(w>=0)continue;
   // clip to z >= NEAR, project
   float P[8][3];int m=0;
   for(int j=0;j<q->n;j++){float*u=q->p[j],*t=q->p[(j+1)%q->n];float A[3]={u[b]-o[b],u[d]-o[d],sg*(u[a]-o[a])},B[3]={t[b]-o[b],t[d]-o[d],sg*(t[a]-o[a])};
    if(A[2]>=NEAR)memcpy(P[m++],A,12);
    if((A[2]>=NEAR)!=(B[2]>=NEAR)){float e=(NEAR-A[2])/(B[2]-A[2]);for(int g=0;g<3;g++)P[m][g]=A[g]+e*(B[g]-A[g]);m++;}}
   if(m<3)continue;
   for(int j=0;j<m;j++){float iz=1/P[j][2];P[j][0]=(P[j][0]*iz+1)*N/2;P[j][1]=(P[j][1]*iz+1)*N/2;P[j][2]=iz;}
   for(int j=1;j+1<m;j++){float*A=P[0],*B=P[j],*D=P[j+1];float ar=(B[0]-A[0])*(D[1]-A[1])-(B[1]-A[1])*(D[0]-A[0]);if(fabsf(ar)<1e-6)continue;
    int x0=fmaxf(0,floorf(fminf(A[0],fminf(B[0],D[0])))),x1=fminf(N-1,ceilf(fmaxf(A[0],fmaxf(B[0],D[0]))));
    int y0=fmaxf(0,floorf(fminf(A[1],fminf(B[1],D[1])))),y1=fminf(N-1,ceilf(fmaxf(A[1],fmaxf(B[1],D[1]))));
    for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float px=x+.5f,py=y+.5f;
     float l1=((px-A[0])*(D[1]-A[1])-(py-A[1])*(D[0]-A[0]))/ar,l2=((B[0]-A[0])*(py-A[1])-(B[1]-A[1])*(px-A[0]))/ar;
     if(l1<0||l2<0||l1+l2>1)continue;float z=A[2]+l1*(B[2]-A[2])+l2*(D[2]-A[2]);
     if(z>zb[y*N+x]*1.0002f){ if(q->solid){zb[y*N+x]=z;ib[y*N+x]=i;} else now[i]++; }}}}
  for(int i=0;i<N*N;i++)if(ib[i]>=0)now[ib[i]]++;}
 for(int i=0;i<nf;i++)se[i]+=now[i];}
f=fopen(v[3],"wb");fwrite(see,8,(size_t)nf*nb,f);fclose(f);return 0;}
