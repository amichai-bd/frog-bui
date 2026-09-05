#include <frog/snake_platform.h>
#include <frog/snake_compare.h>
static basic_vm vm;
static int slice(void)
{
    basic_run(&vm,16);
    return vm.error ? -1 : (vm.yielded || vm.ended ? 1 : 0);
}
static int direction(void){return vm.vars['D'-'A'];}
static uint32_t statements(void){return vm.statements;}
static void init(basic_io io,uint32_t f,uint32_t m)
{
    basic_load(&vm,snake_basic_source,io);
    vm.vars['F'-'A']=(int32_t)f;vm.vars['M'-'A']=(int32_t)m;
}
int main(void){return snake_platform_run((snake_engine){init,slice,direction,statements,1});}
