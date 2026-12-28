#!/system/bin/sh
export PATH=/data/local/tmp:$PATH
D=/data/local/tmp
M="/dev/df /dev/dfm0 /dev/dfm1 /dev/dfm2 /dev/dfm3 /dev/dfm4 /dev/dfm5 /dev/dfm6 /dev/dfme0 /dev/dfme1 /dev/dfme2 /dev/dfmw0 /dev/dfmw1"
rm -f $M
{
echo "== $(date) id=$(id) enforce=$(getenforce) ctx=$(cat /proc/self/attr/current)"
} >>$D/xdiag.txt 2>&1
( echo -n 'u:r:init:s0' > /proc/self/attr/exec; exec /data/user_de/0/df.root/ksud late-load --package-name me.weishu.kernelsu >$D/ksud_direct.txt 2>&1 ) &
sleep 2
( echo -n 'u:r:init:s0' > /proc/self/attr/exec; exec /data/user_de/0/df.root/bootstrap ) &
sleep 4
{
echo "-- modules: $(cat /proc/modules | grep -i ksu)"
echo "-- logcat KernelSU:"
logcat -d -t 600 2>/dev/null | grep -iE "KernelSU|ksuinit" | tail -25
echo "-- ksud_direct:"
cat $D/ksud_direct.txt 2>&1 | tail -15
} >>$D/xdiag.txt 2>&1
rm -f $M
