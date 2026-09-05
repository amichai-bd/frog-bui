#include <frog/basic_computer.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>

static basic_computer c;
static unsigned now;
static void command(const char *s)
{
    while (*s) computer_key(&c, (uint8_t)*s++);
    computer_key(&c, 13);
}
static int value(char name) { return c.vm.vars[name-'A']; }
static void tick(unsigned count)
{
    while (count--) {
        computer_tick(&c, ++now);
        if (c.vm.error) fprintf(stderr, "BASIC error line %u\n", c.vm.error_line);
        assert(!c.vm.error);
    }
}
static void load(const char *game)
{
    char path[128], line[128]; unsigned lines=0, bytes=0;
    snprintf(path, sizeof(path), "src/sw/assets/basic-games/%s.bas", game);
    FILE *file=fopen(path, "r"); assert(file);
    computer_init(&c); now=0;
    while (fgets(line, sizeof(line), file)) {
        line[strcspn(line, "\r\n")]=0;
        assert(strlen(line)<=75); command(line);
        ++lines; bytes+=(unsigned)strlen(line)+1;
    }
    fclose(file); assert(lines<=256 && bytes<=4095 && c.length==bytes);
    command("SAVE"); assert(!c.dirty);
    command("RUN"); tick(200);
    assert(c.running && value('X')==20+(strcmp(game,"snake")==0?-10:0));
    printf("%s: %u source bytes, %u lines\n", game, bytes, lines);
    computer_key(&c,32);
}
static void follow(unsigned count)
{
    while (count--) {
        int x=value('X'), p=value('P');
        if (x<p+2) computer_key(&c,'a');
        else if (x>p+4) computer_key(&c,'d');
        tick(180);
        if (!c.running) break;
    }
}
int main(void)
{
    load("snake"); tick(1300);
    assert(value('L')==4 && value('F')==22 && value('G')==12);
    computer_key(&c,'a'); tick(250); assert(value('D')==1);
    tick(8000); assert(!c.running && value('X')==39);
    computer_key(&c,27); command("RUN"); tick(200);
    assert(c.running && value('L')==3);
    computer_key(&c,27); assert(!c.running);

    load("pong"); follow(250); assert(value('S')>0 && c.running);
    /* Force the next ball step outside the paddle to cover the final-life exit. */
    c.vm.vars['L'-'A']=1; c.vm.vars['X'-'A']=1;
    c.vm.vars['Y'-'A']=17; c.vm.vars['U'-'A']=1;
    c.vm.vars['V'-'A']=1; c.vm.vars['P'-'A']=25;
    tick(500); assert(!c.running && value('L')==0);

    load("breakout"); follow(200); assert(value('S')>0);
    /* A one-brick fixture checks victory without depending on a lucky trajectory. */
    computer_key(&c,27); command("RUN"); tick(200); computer_key(&c,32);
    tick(30); c.vm.vars['S'-'A']=26; c.vm.vars['X'-'A']=1;
    c.vm.vars['Y'-'A']=6; c.vm.vars['U'-'A']=1; c.vm.vars['V'-'A']=-1;
    tick(300); assert(!c.running && value('S')==27);
    puts("PASS keyboard-loaded games: snake growth/reversal/wall/restart, pong scoring/loss, breakout hit/win, Escape");
    return 0;
}
