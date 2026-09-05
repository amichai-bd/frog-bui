#include <frog/snake_platform.h>
#include <frog/snake_compare.h>
static snake_c game;
static int slice(void) {snake_c_step(&game);return 1;}
static int direction(void) {return game.direction;}
static uint32_t statements(void) {return 0;}
static void init(basic_io io,uint32_t f,uint32_t m){snake_c_init(&game,io,f,m);}
int main(void){return snake_platform_run((snake_engine){init,slice,direction,statements,0});}
