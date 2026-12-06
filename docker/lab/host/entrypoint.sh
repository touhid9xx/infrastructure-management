#!/bin/bash
# Role selected by ROLE env (set per-node in infra-demo.clab.yml).
set -u

case "${ROLE:-host}" in
  nfs)
    mkdir -p /exports /var/run/ganesha
    cat > /etc/ganesha/ganesha.conf <<'CONF'
LOG {
  Default_Log_Level = EVENT;
}
NFS_Core_Param {
  Protocols = 4;
  Enable_NLM = false;
  Enable_RQUOTA = false;
}
EXPORT {
  Export_Id = 1;
  Path = /exports;
  Pseudo = /exports;
  Access_Type = RW;
  Squash = no_root_squash;
  Protocols = 4;
  Transports = TCP;
}
CONF
    echo "demo lab export" > /exports/README.txt
    rpcbind -w || true
    ganesha.nfsd -F -L STDERR &
    GANESHA_PID=$!
    sleep 3
    if kill -0 "$GANESHA_PID" 2>/dev/null; then
      wait "$GANESHA_PID"
    else
      echo "ERROR: ganesha.nfsd exited during startup (see log above); node kept alive degraded" >&2
    fi
    exec sleep infinity
    ;;
  iscsi)
    mkdir -p /iscsi-data
    if [ ! -f /iscsi-data/disk.img ]; then
      dd if=/dev/zero of=/iscsi-data/disk.img bs=1M count=1024
    fi
    tgtd
    sleep 2
    tgtadm --lld iscsi --op new --mode target --tid 1 -T iqn.2026-12.lab:disk1
    tgtadm --lld iscsi --op new --mode logicalunit --tid 1 --lun 1 -b /iscsi-data/disk.img
    tgtadm --lld iscsi --op bind --mode targetinfo --tid 1 -I ALL
    echo "iscsi target iqn.2026-12.lab:disk1 online on LUN 1"
    exec sleep infinity
    ;;
  *)
    echo "lab host ready (ROLE=${ROLE:-host})"
    exec sleep infinity
    ;;
esac
