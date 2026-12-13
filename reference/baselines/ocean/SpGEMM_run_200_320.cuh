    }

};

class SpGEMM {
public:
    SpGEMM(const Config& config) : config_(config) {}

    std::shared_ptr<cuCSR> run(std::shared_ptr<cuCSR> A, std::shared_ptr<cuCSR> B) {

        cuTimer timer;
        Workspace workspace(A, B);
        Timing timing;

        cudaMemPool_t mempool;
        auto device = 0;
        cudaDeviceGetDefaultMemPool(&mempool, device);
        uint64_t threshold = UINT64_MAX;
        cudaMemPoolSetAttribute(mempool, cudaMemPoolAttrReleaseThreshold, &threshold);

        double time = 0.0;
        for (int i = 0; i < config_.warmup_iters + config_.bench_iters; ++i) {
            if (i == config_.warmup_iters) {
                timing.reset();
            }

            workspace.C->reset(workspace.streams[0]);

            cudaDeviceSynchronize();
            timer.startTimer();

            prologue(workspace, config_, timing);
            
            analysis(workspace, config_, timing);
            
            
            if (workspace.ana1_type == 1) {
                if (workspace.hll_log2_precision == 5)
                    sample_kernel<5>(workspace, config_, timing);
                else if (workspace.hll_log2_precision == 6)
                    sample_kernel<6>(workspace, config_, timing);
                else 
                    throw std::invalid_argument("Unsupported HLL precision");
            }

            if (workspace.ana1_type == 1 && workspace.ana2_type == 0) {
                symbolic_kernel(workspace, config_, timing);
            }

            if (workspace.ana1_type == 1 && workspace.ana2_type == 1) {
                if (workspace.hll_log2_precision == 5)
                    est_kernel<5>(workspace, config_, timing);
                else if (workspace.hll_log2_precision == 6)
                    est_kernel<6>(workspace, config_, timing);
                else 
                    throw std::invalid_argument("Unsupported HLL precision");
            }
            
            if (workspace.ana1_type == 0) {
                numeric_kernel_ultrasparse(workspace, config_, timing);
            } else if (workspace.ana1_type == 2) {
                numeric_kernel_fat(workspace, config_, timing);
            } else if (workspace.ana2_type == 0) {
                numeric_kernel_precise(workspace, config_, timing);
            } else {
                numeric_kernel_est(workspace, config_, timing);
            }

            timer.stopTimer();

            int matrix_type = 0;
            if (workspace.ana1_type == 0) {
                matrix_type = 0;
            } else if (workspace.ana1_type == 2) {
                matrix_type = 3;
            } else if (workspace.ana2_type == 0) {
                matrix_type = 1;
            } else {
                matrix_type = 2;
            }

#ifndef QUIET
            std::cout << "Iteration " << i << " done. Time: " << timer.getElapsedTime() << " ms\n";
            std::cout << "Matrix type: " << matrix_type << std::endl;
#endif

            if (i >= config_.warmup_iters) {
                time += timer.getElapsedTime();
            }
            if (i != config_.warmup_iters + config_.bench_iters - 1) {
                deallocate(workspace, config_, timing);
            }
            if (config_.print_memory) {
                printMemInfo();
            }
        }
        
        std::cout << "Average SpGEMM time over " << config_.bench_iters << " iters: " 
                  << (time / config_.bench_iters) << " ms\n";

        if (config_.track_stage_times) {
            timing.report(config_.bench_iters, workspace.total_products * 2, time / config_.bench_iters);
        }

        if (config_.output_stats) {
            stats_ = save_workspace_to_json(workspace, config_);
            if (config_.track_stage_times) {
                stats_["timing"] = timing.save_to_json(config_.bench_iters);
            }
            stats_["total_time"] = time / config_.bench_iters;
            stats_["gflops"] = (workspace.total_products * 2) / (time / config_.bench_iters) / 1e6;
        }

        return workspace.C;
    }

    json get_stats() const {
        return stats_;
    }

private:
