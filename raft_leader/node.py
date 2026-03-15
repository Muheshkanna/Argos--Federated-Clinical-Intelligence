from pysyncobj import SyncObj, SyncObjConf, replicated
import time
import uuid

class ArgoRaftNode(SyncObj):
    """
    Implements Raft consensus for electing a round leader.
    In Argos, the leader also hosts the Flower Aggregator for that round.
    If the current leader fails, Raft triggers an election to pick a new one.
    """
    def __init__(self, self_addr, partner_addrs, hospital_id):
        # Configuration for Raft timeouts (Layer 5: pysyncobj)
        conf = SyncObjConf(
            appendEntriesPeriod=0.1,  # Fast failover
            electionTimeout=0.5,
        )
        super(ArgoRaftNode, self).__init__(self_addr, partner_addrs, conf)
        self.hospital_id = hospital_id
        self.__current_round = 0
        self.__leader_status = "FOLLOWER"

    @replicated
    def set_round(self, round_num):
        """Replicated state across all healthy nodes."""
        self.__current_round = round_num

    def get_round(self):
        """Local getter for the current federated round."""
        return self.__current_round

    def am_i_leader(self):
        """Check if this hospital is the current Raft leader."""
        return self._isLeader()

    def run_election_loop(self):
        """Main service loop for monitoring leader health."""
        while True:
            if self.am_i_leader():
                if self.__leader_status != "LEADER":
                    print(f"[{self.hospital_id}] I am now the ROUND LEADER. Starting Aggregator...")
                    self.__leader_status = "LEADER"
            else:
                if self.__leader_status == "LEADER":
                    print(f"[{self.hospital_id}] Lost leadership! Turning off Aggregator.")
                self.__leader_status = "FOLLOWER"
            
            time.sleep(1)

def start_raft_node(self_port, peers, hospital_id):
    """Bootstrapper for the Raft node."""
    self_addr = f"localhost:{self_port}"
    peer_addrs = [f"localhost:{p}" for p in peers]
    node = ArgoRaftNode(self_addr, peer_addrs, hospital_id)
    return node
