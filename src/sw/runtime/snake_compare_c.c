#include <frog/snake_compare.h>
static void draw(snake_c *s, int x, int y, int value) { s->io.draw(s->io.context,x,y,value); }
static void status(snake_c *s) { s->io.status(s->io.context,s->length-4,s->phase); }
static int occupied(snake_c *s,int x,int y,int count)
{
    for(int i=0;i<count;++i) if(s->x[i]==x && s->y[i]==y) return 1;
    return 0;
}
static void food(snake_c *s)
{
    for(int tries=0;tries<8;++tries) {
        s->apple_x=s->io.peek(s->io.context,s->food_address+(uint32_t)s->food_index*2u);
        s->apple_y=s->io.peek(s->io.context,s->food_address+(uint32_t)s->food_index*2u+1u);
        if(++s->food_index==8) s->food_index=0;
        if(!occupied(s,s->apple_x,s->apple_y,s->length)) return;
    }
    for(int y=1;y<20;++y) for(int x=1;x<43;++x)
        if(!occupied(s,x,y,s->length)) {s->apple_x=x;s->apple_y=y;return;}
}
void snake_c_init(snake_c *s,basic_io io,uint32_t f,uint32_t m)
{
    *s=(snake_c){0};s->io=io;s->food_address=f;s->scratch_address=m;s->length=4;
    s->io.poke(s->io.context,s->scratch_address,0);
    status(s);
    for(int i=0;i<4;++i) {s->x[i]=12-i;s->y[i]=10;draw(s,s->x[i],10,219);}
    food(s);draw(s,s->apple_x,s->apple_y,4);draw(s,12,10,178);
}
void snake_c_step(snake_c *s)
{
    int k=s->io.key(s->io.context),x=s->x[0],y=s->y[0],grow,tx,ty;
    if(k=='r') {snake_c_init(s,s->io,s->food_address,s->scratch_address);return;}
    if(k=='q') {s->phase=4;status(s);return;}
    if(s->phase==0) {if(k==13){s->phase=1;status(s);}return;}
    if(s->phase>=3) return;
    if(k=='p') {s->phase=3-s->phase;status(s);return;}
    if(s->phase==2) return;
    if(k=='w'&&s->direction!=1)s->direction=3;
    if(k=='s'&&s->direction!=3)s->direction=1;
    if(k=='a'&&s->direction!=0)s->direction=2;
    if(k=='d'&&s->direction!=2)s->direction=0;
    if(s->direction==0)++x;
    if(s->direction==1)++y;
    if(s->direction==2)--x;
    if(s->direction==3)--y;
    grow=x==s->apple_x&&y==s->apple_y&&s->length<96;
    if(x<1||x>42||y<1||y>19||occupied(s,x,y,s->length-1+grow)) {
        s->phase=3;status(s);return;
    }
    tx=s->x[s->length-1];ty=s->y[s->length-1];s->length+=grow;
    for(int i=s->length-1;i>0;--i){s->x[i]=s->x[i-1];s->y[i]=s->y[i-1];}
    s->x[0]=x;s->y[0]=y;
    if(!grow)draw(s,tx,ty,32);
    draw(s,s->x[1],s->y[1],219);draw(s,x,y,178);
    ++s->ticks;s->io.poke(s->io.context,s->scratch_address,(uint32_t)s->ticks);
    if(grow){food(s);draw(s,s->apple_x,s->apple_y,4);status(s);}
}
