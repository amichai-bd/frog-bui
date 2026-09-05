#include <frog/basic_computer.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
static basic_computer c;
static void command(const char *s)
{ while(*s)computer_key(&c,(uint8_t)*s++);computer_key(&c,13); }
static int screen(const char *s)
{ char text[2401];memcpy(text,c.screen,2400);text[2400]=0;return strstr(text,s)!=0; }
static void ticks(unsigned from,unsigned to)
{ for(unsigned i=from;i<to;++i)computer_tick(&c,i); }
static void randomized_editor(void)
{
    static char lines[128][76];char entered[76],expected[4096];unsigned seed=7813;
    computer_init(&c);
    for(unsigned trial=0;trial<10000;++trial){
        seed=seed*1664525u+1013904223u;unsigned n=(seed>>16)&127u;
        if(seed&3u){snprintf(entered,sizeof(entered),"%u PRINT %u",n,seed&65535u);strcpy(lines[n],entered);}
        else{snprintf(entered,sizeof(entered),"%u",n);lines[n][0]=0;}
        command(entered);expected[0]=0;
        for(unsigned i=0;i<128;++i)if(lines[i][0]){strcat(expected,lines[i]);strcat(expected,"\n");}
        assert(!strcmp(c.editor,expected)&&c.length==strlen(expected));
    }
}
int main(void)
{
    computer_init(&c);assert(screen("FROG BASIC COMPUTER"));
    command("NEW HELLO");command("30 END");command("10 PRINT \"hello frog\"");command("20 PRINT -2147483648");
    assert(strstr(c.editor,"10 PRINT")==c.editor);command("SAVE");assert(!c.dirty);
    command("NEW OTHER");command("OPEN HELLO");assert(strstr(c.editor,"hello frog"));
    command("999");assert(!c.dirty&&screen("LINE NOT FOUND"));
    command("RUN");ticks(0,100);assert(!c.running&&!c.vm.error);
    assert(screen("hello frog")&&screen("-2147483648")&&screen("PROGRAM ENDED"));
    command("EDIT 10");assert(!strcmp(c.command,"10 PRINT \"hello frog\""));
    while(c.command_length)computer_key(&c,8);
    command("10 PRINT \"edited on cpu\"");command("SAVE");command("RUN");ticks(100,200);assert(screen("edited on cpu"));
    computer_key(&c,27);command("20");assert(!strstr(c.editor,"20 PRINT"));
    command("OPEN HELLO");assert(screen("UNSAVED EDITS"));command("OPEN! HELLO");assert(strstr(c.editor,"20 PRINT"));
    command("NEW WAITING");command("10 WAIT 1000");command("20 PRINT \"after wait\"");command("30 END");
    command("RUN");computer_tick(&c,200);ticks(201,1200);assert(c.running&&!screen("after wait"));
    computer_tick(&c,1200);assert(!c.running&&screen("after wait"));
    computer_key(&c,27);command("NEW! LOOP");command("10 GOTO 10");command("RUN");ticks(1201,1210);
    assert(c.running&&c.vm.statements==144);computer_key(&c,27);assert(!c.running&&screen("GOTO 10"));
    command("10 PRINT \"unterminated");command("RUN");computer_tick(&c,1211);assert(!c.running&&screen("ERROR AT BASIC LINE 10"));
    computer_key(&c,27);command("NEW! KEYS");command("10 LET K = KEY()");command("20 IF K = 0 THEN 10");
    command("30 PRINT K");command("40 END");command("RUN");computer_key(&c,'a');ticks(1212,1220);assert(screen("97")&&!c.running);
    computer_key(&c,27);command("SAVE");command("NEW B");command("SAVE");command("NEW C");command("SAVE");
    command("NEW D");command("SAVE");assert(screen("DIRECTORY FULL"));
    command("DELETE B");command("SAVE");assert(!strcmp(c.names[2],"D"));
    command("SAVE HELLO");assert(screen("FILE EXISTS"));command("OPEN HELLO");assert(strstr(c.editor,"edited on cpu"));
    command("NEW BIG");
    char line[76];for(unsigned i=0;i<80;++i){snprintf(line,sizeof(line),"%u REM %060u",i,0u);command(line);}
    assert(c.length<4096&&screen("EDITOR FULL"));unsigned saved=c.length;
    command("SAVE!");assert(c.length==saved);
    command("NEW! LIMIT");
    for(unsigned i=0;i<256;++i){snprintf(line,sizeof(line),"%u REM",i);command(line);}
    saved=c.length;command("256 REM");assert(c.length==saved&&screen("256 LINE LIMIT"));
    command("128");command("256 END");assert(strstr(c.editor,"256 END"));
    command("NEW! BADWAIT");command("10 WAIT -1");command("RUN");computer_tick(&c,1300);
    assert(screen("ERROR AT BASIC LINE 10"));
    computer_key(&c,27);command("10 PRINT \"no write\" junk");command("RUN");computer_tick(&c,1301);
    assert(screen("ERROR AT BASIC LINE 10")&&!screen("no write"));
    computer_key(&c,27);command("10 POKE 255, 77");command("20 PRINT PEEK(255)");command("30 END");
    command("RUN");computer_tick(&c,1302);assert(screen("77")&&!c.vm.error);
    computer_key(&c,27);command("NEW! WRAP");command("10 WAIT 20");command("20 END");
    c.now=0xfffffff0u;command("RUN");computer_tick(&c,0xfffffff0u);
    computer_tick(&c,3);assert(c.running);computer_tick(&c,4);assert(!c.running);
    computer_key(&c,27);command("NEW! SIGNED");
    command("10 STATUS -2147483648,-1");command("20 END");command("RUN");
    computer_tick(&c,5);assert(screen("-2147483648")&&screen("-1")&&!c.vm.error);
    randomized_editor();
    puts("PASS RAM files, ordered editor, deletion, recall/backspace, dirty/overwrite guards, capacity, PRINT, WAIT, KEY, Escape, errors");
    puts("PASS 10000 independently modeled editor mutations and WAIT deadline rollover");
    return 0;
}
