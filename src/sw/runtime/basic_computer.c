#include <frog/basic_computer.h>

static unsigned length(const char *s) { unsigned n=0; while(s[n])++n; return n; }
static void copy(char *to,const char *from) { do { *to++=*from; } while(*from++); }
static char upper(char c) { return c>='a'&&c<='z'?(char)(c-'a'+'A'):c; }
static int equal(const char *a,const char *b) { while(*a&&upper(*a)==upper(*b)){++a;++b;} return !*a&&!*b; }
static void fill(uint8_t *p,unsigned n,uint8_t value) { while(n--)*p++=value; }
static unsigned decimal(char *s,uint32_t value)
{
    char reverse[10];unsigned n=0;
    do {
        uint32_t q=0,r=0;
        for(int bit=31;bit>=0;--bit){r=(r<<1)|((value>>(unsigned)bit)&1u);if(r>=10){r-=10;q|=1u<<(unsigned)bit;}}
        reverse[n++]=(char)('0'+r);value=q;
    } while(value);
    for(unsigned i=0;i<n;++i)s[i]=reverse[n-i-1];
    s[n]=0;return n;
}
static void text(basic_computer *c,unsigned row,unsigned col,const char *s)
{
    while(*s&&col<80&&row<30)c->screen[row*80+col++]=(uint8_t)*s++;
    c->screen_dirty=1;
}
static void number(basic_computer *c,unsigned row,unsigned col,uint32_t n)
{ char s[11];decimal(s,n);text(c,row,col,s); }
static void signed_number(basic_computer *c,unsigned row,unsigned col,int32_t n)
{
    uint32_t magnitude=(uint32_t)n;
    if(n<0){text(c,row,col++,"-");magnitude=0u-magnitude;}
    number(c,row,col,magnitude);
}
static void message(basic_computer *c,const char *s)
{ copy(c->message,s);fill(c->screen+27*80,80,' ');text(c,27,1,s); }
static void prompt(basic_computer *c)
{
    fill(c->screen+28*80,80,' ');text(c,28,0,"> ");text(c,28,2,c->command);
    c->screen[28*80+2+c->command_length]='_';c->screen_dirty=1;
}
static unsigned label(const char *s)
{ unsigned n=0;while(*s>='0'&&*s<='9')n=n*10u+(unsigned)(*s++-'0');return n; }
static unsigned line_end(const char *s,unsigned pos)
{ while(s[pos]&&s[pos]!='\n')++pos;return s[pos]?pos+1:pos; }
static void editor_view(basic_computer *c)
{
    c->output_view=0;fill(c->screen,2400,' ');
    text(c,0,1,"FROG BASIC COMPUTER");text(c,0,52,"RAM / SESSION STORAGE");
    text(c,1,1,c->name);text(c,1,19,c->dirty?"MODIFIED":"SAVED / CLEAN");
    number(c,1,42,c->length);text(c,1,48,"/ 4095 BYTES");
    fill(c->screen+2*80,80,'-');text(c,3,63,"RAM FILES");
    unsigned row=4;
    for(unsigned i=0;i<4;++i)if(c->names[i][0]){
        text(c,row++,63,c->names[i]);number(c,row,63,c->lengths[i]);text(c,row++,69,"BYTES");++row;
    }
    unsigned pos=0;row=3;
    while(c->editor[pos]&&label(c->editor+pos)<c->first_line)pos=line_end(c->editor,pos);
    while(c->editor[pos]&&row<26){
        unsigned end=line_end(c->editor,pos),col=1;
        for(unsigned i=pos;i<end&&c->editor[i]!='\n';++i){
            if(col<61)c->screen[row*80+col++]=(uint8_t)c->editor[i];else c->screen[row*80+60]='>';
        }
        ++row;pos=end;
    }
    for(row=3;row<26;++row)c->screen[row*80+62]='|';
    message(c,c->message);prompt(c);c->screen_dirty=1;
}
static int find(basic_computer *c,const char *name)
{ for(int i=0;i<4;++i)if(c->names[i][0]&&equal(c->names[i],name))return i;return -1; }
static int valid_name(const char *name)
{
    unsigned n=length(name);if(!n||n>12)return 0;
    for(unsigned i=0;i<n;++i){char ch=upper(name[i]);if(!((ch>='A'&&ch<='Z')||(ch>='0'&&ch<='9')||ch=='_'||ch=='-'||ch=='.'))return 0;}
    return 1;
}
static void name_copy(char *to,const char *from)
{ while(*from)*to++=upper(*from++);*to=0; }
static void edit_line(basic_computer *c,char *line)
{
    char *body=line;uint32_t n=0;
    while(*body>='0'&&*body<='9'){n=n*10u+(uint32_t)(*body++-'0');if(n>65535){message(c,"LINE NUMBER MUST BE 0..65535");return;}}
    if(*body&&*body!=' '){message(c,"SPACE REQUIRED AFTER LINE NUMBER");return;}
    while(*body==' ')++body;
    unsigned pos=0;
    while(c->editor[pos]&&label(c->editor+pos)<n)pos=line_end(c->editor,pos);
    unsigned end=pos;
    if(c->editor[pos]&&label(c->editor+pos)==n)end=line_end(c->editor,pos);
    unsigned add=*body?length(line)+1u:0u;
    if(!add&&end==pos){message(c,"LINE NOT FOUND");return;}
    if(add&&end==pos){
        unsigned count=0;
        for(unsigned i=0;c->editor[i];++i)if(c->editor[i]=='\n')++count;
        if(count>=BASIC_LINES){message(c,"256 LINE LIMIT - LINE NOT CHANGED");return;}
    }
    if(c->length-(end-pos)+add>=COMPUTER_BYTES){message(c,"EDITOR FULL - LINE NOT CHANGED");return;}
    if(add>end-pos){
        unsigned delta=add-(end-pos);
        for(unsigned i=c->length+1;i>end;--i)c->editor[i-1+delta]=c->editor[i-1];
    }else{
        for(unsigned i=end;i<=c->length;++i)c->editor[pos+add+i-end]=c->editor[i];
    }
    for(unsigned i=0;i<add;++i)c->editor[pos+i]=i+1==add?'\n':line[i];
    c->length=c->length-(end-pos)+add;c->dirty=1;
    /* Keep nearby lines visible while entering or editing a program. */
    unsigned before=0,start=0;
    while(start<pos){++before;start=line_end(c->editor,start);}
    if(before>=22){start=0;for(unsigned i=0;i<before-21;++i)start=line_end(c->editor,start);c->first_line=label(c->editor+start);}
    else c->first_line=0;
    message(c,add?"LINE STORED":"LINE DELETED");editor_view(c);
}
static void output_newline(basic_computer *c)
{
    c->output_col=1;
    if(++c->output_row>25){
        for(unsigned i=3*80;i<25*80;++i)c->screen[i]=c->screen[i+80];
        fill(c->screen+25*80,80,' ');c->output_row=25;
    }
    c->screen_dirty=1;
}
static void print(void *context,const char *s,uint32_t n)
{
    basic_computer *c=context;
    while(n--){if(c->output_col>=79)output_newline(c);c->screen[c->output_row*80+c->output_col++]=(uint8_t)*s++;}
    output_newline(c);
}
static int32_t key(void *context)
{
    basic_computer *c=context;if(c->head==c->tail)return 0;
    uint8_t result=c->keys[c->tail];c->tail=(c->tail+1u)&63u;return result;
}
static int32_t peek(void *context,uint32_t address)
{ basic_computer *c=context;if(address<256)return c->scratch[address];return -1; }
static int poke(void *context,uint32_t address,uint32_t value)
{ basic_computer *c=context;if(address>=256)return 0;c->scratch[address]=(uint8_t)value;return 1; }
static void draw(void *context,int32_t x,int32_t y,int32_t value)
{
    basic_computer *c=context;
    if(x>=0&&x<80&&y>=0&&y<23){c->screen[((unsigned)y+3)*80+(unsigned)x]=(uint8_t)value;c->screen_dirty=1;}
}
static void status(void *context,int32_t score,int32_t phase)
{
    basic_computer *c=context;fill(c->screen+80,80,' ');
    text(c,1,1,c->name);text(c,1,20,"SCORE");signed_number(c,1,26,score);
    text(c,1,44,"STATE");signed_number(c,1,50,phase);
}
static void run(basic_computer *c)
{
    if(!c->length){message(c,"EMPTY PROGRAM");return;}
    basic_io io={c,key,peek,poke,draw,status,print};
    if(!basic_load(&c->vm,c->editor,io)){message(c,"CANNOT RUN - INVALID LINE TABLE");return;}
    c->running=1;c->output_view=1;c->head=c->tail=0;c->deadline=c->now;++c->starts;
    c->output_row=3;c->output_col=1;fill(c->screen,2400,' ');
    text(c,0,1,"FROG BASIC COMPUTER / RUN");text(c,1,1,c->name);
    message(c,"RUNNING");text(c,28,1,"ESC  STOP");
}
static void execute(basic_computer *c,char *command)
{
    while(*command==' ')++command;
    if(*command>='0'&&*command<='9'){edit_line(c,command);return;}
    char *arg=command;while(*arg&&*arg!=' ')++arg;
    if(*arg)*arg++=0;
    while(*arg==' ')++arg;
    unsigned n=length(arg);while(n&&arg[n-1]==' ')arg[--n]=0;
    if(equal(command,"RUN")&&!*arg){run(c);return;}
    if(equal(command,"STOP")&&!*arg){c->running=0;message(c,"STOPPED");editor_view(c);return;}
    if(equal(command,"LIST")||equal(command,"EDIT")){
        unsigned target=0;for(unsigned i=0;arg[i];++i){if(arg[i]<'0'||arg[i]>'9'||target>6553){message(c,"INVALID LINE NUMBER");return;}target=target*10u+(unsigned)(arg[i]-'0');}
        if(target>65535){message(c,"INVALID LINE NUMBER");return;}
        c->first_line=target;editor_view(c);
        if(equal(command,"EDIT")){
            unsigned pos=0;while(c->editor[pos]&&label(c->editor+pos)<target)pos=line_end(c->editor,pos);
            if(!c->editor[pos]||label(c->editor+pos)!=target){message(c,"LINE NOT FOUND");return;}
            unsigned i=0;while(c->editor[pos+i]&&c->editor[pos+i]!='\n'&&i<COMPUTER_COMMAND-1){c->command[i]=c->editor[pos+i];++i;}
            c->command[i]=0;c->command_length=i;prompt(c);
        }
        return;
    }
    if(equal(command,"FILES")&&!*arg){editor_view(c);message(c,"RAM DIRECTORY");return;}
    if(equal(command,"HELP")&&!*arg){
        c->output_view=1;fill(c->screen,2400,' ');text(c,0,1,"FROG BASIC / COMMANDS");
        text(c,3,1,"NEW name       OPEN name       SAVE [name]       FILES");
        text(c,5,1,"LIST [line]    EDIT line       DELETE name       RUN");
        text(c,7,1,"Numbered text inserts or replaces a line; a number alone deletes it.");
        text(c,9,1,"EDIT recalls a line. Backspace edits it. Enter stores it.");
        text(c,11,1,"Escape stops running BASIC and returns to the editor.");
        text(c,13,1,"NEW! / OPEN! discard unsaved edits. SAVE! permits overwrite.");
        text(c,15,1,"PRINT string or number. WAIT milliseconds. KEY() is nonblocking.");
        text(c,17,1,"DRAW x,y,glyph uses an 80x23 canvas. PEEK/POKE use scratch 0..255.");
        text(c,19,1,"Four files, 4095 source bytes each. RAM files disappear on reset.");
        message(c,"HELP");return;
    }
    int is_new=equal(command,"NEW")||equal(command,"NEW!");
    int is_open=equal(command,"OPEN")||equal(command,"OPEN!");
    int is_save=equal(command,"SAVE")||equal(command,"SAVE!");
    int is_delete=equal(command,"DELETE");
    if(!is_new&&!is_open&&!is_save&&!is_delete){message(c,"UNKNOWN COMMAND - HELP");return;}
    if(is_save&&!*arg)arg=c->name;
    if(!valid_name(arg)){message(c,"NAME: 1..12 LETTERS, DIGITS, . _ -");return;}
    int slot=find(c,arg);
    if((is_new||is_open)&&c->dirty&&command[length(command)-1]!='!'){message(c,"UNSAVED EDITS - SAVE OR USE NEW! / OPEN!");return;}
    if(is_new){
        if(slot>=0){message(c,"FILE EXISTS - USE OPEN");return;}
        c->editor[0]=0;c->length=0;c->first_line=0;c->dirty=0;name_copy(c->name,arg);
        message(c,"NEW BUFFER");editor_view(c);return;
    }
    if(is_open){
        if(slot<0){message(c,"FILE NOT FOUND");return;}
        copy(c->editor,c->files[slot]);c->length=c->lengths[slot];name_copy(c->name,c->names[slot]);
        c->dirty=0;c->first_line=0;message(c,"FILE OPENED");editor_view(c);return;
    }
    if(is_delete){
        if(slot<0){message(c,"FILE NOT FOUND");return;}
        c->names[slot][0]=0;c->files[slot][0]=0;c->lengths[slot]=0;
        if(equal(c->name,arg))c->dirty=1;
        message(c,"FILE DELETED");editor_view(c);return;
    }
    if(slot>=0&&!equal(c->name,arg)&&!equal(command,"SAVE!")){message(c,"FILE EXISTS - SAVE! TO OVERWRITE");return;}
    if(slot<0){for(int i=0;i<4;++i)if(!c->names[i][0]){slot=i;break;}}
    if(slot<0){message(c,"RAM DIRECTORY FULL - DELETE A FILE");return;}
    copy(c->files[slot],c->editor);c->lengths[slot]=c->length;name_copy(c->names[slot],arg);name_copy(c->name,arg);
    c->dirty=0;message(c,"FILE SAVED TO RAM");editor_view(c);
}
void computer_init(basic_computer *c)
{
    *c=(basic_computer){0};copy(c->name,"UNTITLED");copy(c->message,"READY");editor_view(c);
}
void computer_key(basic_computer *c,uint8_t ch)
{
    ++c->received;
    if(ch==27){c->running=0;c->head=c->tail=0;c->command[0]=0;c->command_length=0;message(c,"READY");editor_view(c);return;}
    if(c->running){unsigned next=(c->head+1u)&63u;if(next==c->tail)++c->dropped;else{c->keys[c->head]=ch;c->head=next;}return;}
    if(ch==8||ch==127){if(c->command_length)c->command[--c->command_length]=0;prompt(c);return;}
    if(ch==13||ch==10){
        char line[COMPUTER_COMMAND];copy(line,c->command);c->command[0]=0;c->command_length=0;
        ++c->commands;execute(c,line);if(!c->running)prompt(c);return;
    }
    if(ch>=32&&ch<=126){
        if(c->command_length>=COMPUTER_COMMAND-1){message(c,"INPUT LINE FULL");return;}
        c->command[c->command_length++]=(char)ch;c->command[c->command_length]=0;prompt(c);
    }
}
void computer_tick(basic_computer *c,uint32_t milliseconds)
{
    c->now=milliseconds;
    if(!c->running||(int32_t)(milliseconds-c->deadline)<0)return;
    basic_run(&c->vm,16);
    if(c->vm.error){
        char s[64]="ERROR AT BASIC LINE ";decimal(s+length(s),c->vm.error_line);
        c->running=0;message(c,s);prompt(c);
    }else if(c->vm.ended){c->running=0;message(c,"PROGRAM ENDED");prompt(c);}
    else if(c->vm.yielded)c->deadline=milliseconds+(c->vm.wait_ms?c->vm.wait_ms:1u);
}
