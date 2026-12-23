/* A process that ignores its words and waits. */
#include <unistd.h>
int main(void) { for (;;) pause(); }
