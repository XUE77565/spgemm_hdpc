# S2RUN meta run_id=dev4 drv_blob=752e296ecbebf413 card_blob=c351610bd0870053 kind=dev start=2026-12-17 10:00:59 +0800 root=/tmp/mainwt head=6e91a221b8a7263148a47711af2a943236bde63b list=dialog/qa-041-dev-list.csv list_blob=8402930075918d901b747f83500d487e4239bce3 rows=130 order=k4>p>ocn rotate=True quiet=load1<=5.0,foreign_cpu<=50.0%,gpu_apps=0 small=<1.0ms→5proc timeout=1500s env_base={'CUDA_VISIBLE_DEVICES': '0', 'USE_MEMPOOL': '1', 'MP_HOST_MB': '8192', 'D6EXP': '0', 'SCOPE2': '1', 'METHOD': 'adaptive'} banned=('ADAPT_EXPAND', 'H2DOVL', 'USE_DEV_POOL', 'HASH_EXPAND') user=xueyizhou pid=2240377 python=3.12.3 arms={"k4": {"env": {}, "path": "/home/xueyizhou/spgemm-certified/spgemm_k4", "sha256": "fe190063c46b807ecbe8f7ffef89913c467daf747e3f9ceb80ae5097e6fb4d77", "type": "ours"}, "ocn": {"cfg": "/home/xueyizhou/spgemm-certified/ocean_bench_upstream.json", "cfg_sha256": "d72b54f224b3588b0ccdb2a525e507ac5123fcd226b204fc1a5737faf7043f59", "convert": "/home/xueyizhou/spgemm-challenge/ocean/convert", "convert_sha256": "ce568d433162c64835464a92690ce6561c6c1fb3be27e347a7100813dcc8bd6e", "cwd": "/home/xueyizhou/spgemm-challenge/ocean", "path": "/home/xueyizhou/spgemm-certified/spgemm_ocean_upstream", "sha256": "7ef679651d10f1a7d847c2d3a11ad258e1b610afccaeceb1d6034ae32905aeaf", "type": "ocean"}, "p": {"env": {"MALLOC_ASYNC": "1"}, "path": "/home/xueyizhou/spgemm-certified/spgemm_k2", "sha256": "64a7ecf8c1d4832c633a84f5205c2eb0b417d47a70f65fbb50575fb38e5fd3a8", "type": "ours"}}
# snapshot:
$ date
2026-12-17 10:00:59 +0800
$ uptime
 10:00:59 up 35 days, 17:16, 39 users,  load average: 1.08, 1.46, 1.50
$ who
yuanbo   pts/0        2026-11-24 16:33 (tmux(3017565).%0)
xuejing  pts/1        2026-12-14 11:11 (10.102.1.30)
yuanbo   pts/2        2026-11-24 22:11 (tmux(3285050).%0)
yuanbo   pts/3        2026-11-23 15:51 (tmux(1935451).%0)
xueyizhou pts/9        2026-12-13 17:00 (tmux(572104).%0)
tangshengzhong pts/8        2026-11-14 19:18 (tmux(1319428).%0)
tangshengzhong pts/4        2026-11-17 00:55 (tmux(1319428).%1)
yuanbo   pts/6        2026-11-18 17:44 (tmux(3579981).%0)
yuanbo   pts/11       2026-11-24 14:29 (tmux(2879002).%0)
yuanbo   pts/17       2026-11-18 22:38 (tmux(3751926).%0)
yuanbo   pts/20       2026-11-19 02:42 (tmux(3719281).%8)
xueyizhou pts/7        2026-12-16 17:20 (10.102.1.22)
xueyizhou pts/10       2026-12-16 17:20 (10.102.1.22)
root     pts/16       2026-11-26 19:56 (tmux(1797840).%0)
$ ps (not xueyizhou, top 15 by cpu)
USER                     PID %CPU %MEM     ELAPSED COMMAND
xuejing              3513646  5.1  0.0  2-22:49:00 htop
root                    3584  1.9  0.0 35-17:15:21 /usr/bin/kubelet --bootstrap-kubeconfig=/etc/kubernetes/bootstrap-kubelet.conf --kubeconfig=/etc/kubernetes/kubelet.conf --config=/var/lib/kubelet/config.yaml --container-runtime-endpoint=unix:///var/run/containerd/containerd.sock --pod-infra-container-image=registry.aliyuncs.com/google_containers/pause:3.9
muyudong             3974258  1.1  0.5    14:37:19 /home/muyudong/.vscode-server/cli/servers/Stable-c1c08d4bc39acf595a956a93846b9cd257d466af/server/node /home/muyudong/.vscode-server/extensions/ms-python.vscode-pylance-2026.4.1/dist/server.bundle.js --cancellationReceive=file:2d74b61ef518bd7c8842b19eeab9c8b6d524375e99 --node-ipc --clientProcessId=3973694
xuejing              2120115  0.9  0.0  4-15:24:17 /home/xuejing/.nvm/versions/node/v26.3.0/lib/node_modules/@openai/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin/codex -c features.code_mode_host=true app-server --listen unix://
root                    2464  0.8  0.0 35-17:15:28 /usr/bin/containerd
xuejing              2961981  0.5  0.0 22-18:14:02 [codex] <defunct>
muyudong             3973694  0.3  0.0    14:37:26 /home/muyudong/.vscode-server/cli/servers/Stable-c1c08d4bc39acf595a956a93846b9cd257d466af/server/node --dns-result-order=ipv4first /home/muyudong/.vscode-server/cli/servers/Stable-c1c08d4bc39acf595a956a93846b9cd257d466af/server/out/bootstrap-fork --type=extensionHost --transformURIs --useHostProxy=false
muyudong             3969695  0.2  0.0    14:38:35 /home/muyudong/.vscode-server/cli/servers/Stable-c1c08d4bc39acf595a956a93846b9cd257d466af/server/node /home/muyudong/.vscode-server/cli/servers/Stable-c1c08d4bc39acf595a956a93846b9cd257d466af/server/out/server-main.js --connection-token=remotessh --accept-server-license-terms --start-server --enable-remote-auto-shutdown --socket-path=/tmp/code-037ca034-7faf-4edb-8787-a9e4ce590c51
root                     224  0.2  0.0 35-17:16:34 [kcompactd1]
muyudong              127701  0.2  0.0    12:34:39 /home/muyudong/.vscode-server/cli/servers/Stable-c1c08d4bc39acf595a956a93846b9cd257d466af/server/node --dns-result-order=ipv4first /home/muyudong/.vscode-server/cli/servers/Stable-c1c08d4bc39acf595a956a93846b9cd257d466af/server/out/bootstrap-fork --type=extensionHost --transformURIs --useHostProxy=false
root                    4140  0.2  0.0 35-17:15:18 /opt/bin/flanneld --ip-masq --kube-subnet-mgr --healthz-port=8081
root                     226  0.2  0.0 35-17:16:34 [kcompactd3]
muyudong              127828  0.2  0.0    12:34:36 /home/muyudong/.vscode-server/extensions/ms-python.python-2026.14.0/python-env-tools/bin/pet server
root                     225  0.2  0.0 35-17:16:34 [kcompactd2]
muyudong             3970061  0.1  0.0    14:38:26 /home/muyudong/.vscode-server/cli/servers/Stable-c1c08d4bc39acf595a956a93846b9cd257d466af/server/node /home/muyudong/.vscode-server/cli/servers/Stable-c1c08d4bc39acf595a956a93846b9cd257d466af/server/out/bootstrap-fork --type=ptyHost --logsPath /home/muyudong/.vscode-server/data/logs/20261216T192224
$ nvidia-smi gpu
index, name, driver_version, temperature.gpu, utilization.gpu [%], memory.used [MiB], power.draw [W]
0, NVIDIA H100 PCIe, 570.195.03, 41, 0 %, 14 MiB, 49.99 W
1, NVIDIA H100 PCIe, 570.195.03, 38, 0 %, 14 MiB, 48.57 W
$ nvidia-smi compute-apps
gpu_uuid, pid, process_name, used_gpu_memory [MiB]
$ leftover timing processes (must be empty)
(empty)

