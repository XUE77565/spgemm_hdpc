#include <cstdio>
int main() {
    cudaDeviceProp p;
    cudaGetDeviceProperties(&p, 0);
    printf("name=%s SM=%d reservedSharedMemPerBlock=%d clockMHz=%d sharedMemPerBlockOptin=%d\n",
           p.name, p.multiProcessorCount, p.reservedSharedMemPerBlock, p.clockRate/1000, p.sharedMemPerBlockOptin);
    return 0;
}
