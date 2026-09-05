#include <frog/cooperative.h>
void frog_cooperative_dispatch(frog_task *tasks, unsigned count)
{
    for (unsigned i=0;i<count;++i) {
        tasks[i].step(tasks[i].context);
        ++tasks[i].dispatches;
    }
}
