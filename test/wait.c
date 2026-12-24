/* A process that ignores its words and waits. Called `wiped`, it first empties the place where they stand, as
   programs do that hide them. */
#include <string.h>
#include <unistd.h>
int main(int n, char **words) {
  if (n > 1 && !strcmp(words[0], "wiped")) memset(words[0], 0, (size_t)(words[n - 1] + strlen(words[n - 1]) + 1 - words[0]));
  for (;;) pause();
}
