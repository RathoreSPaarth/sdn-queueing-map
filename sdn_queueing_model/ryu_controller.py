#!/usr/bin/env python3
"""
Simple Ryu SDN Controller for SDN Queueing Experiments
Focuses on basic forwarding with statistics collection
"""

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ether_types, arp
from ryu.lib import hub
import json
import time
from datetime import datetime

class SimpleSDNController(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]
    
    def __init__(self, *args, **kwargs):
        super(SimpleSDNController, self).__init__(*args, **kwargs)
        
        # MAC learning table: {dpid: {mac: port}}
        self.mac_to_port = {}
        
        # Statistics
        self.stats = {
            'packets_to_controller': 0,
            'packets_forwarded': 0,
            'flow_installations': 0,
            'arp_packets': 0,
            'ip_packets': 0,
            'start_time': datetime.now().isoformat()
        }
        
        # Flow timeouts
        self.arp_idle_timeout = 300
        self.arp_hard_timeout = 600
        self.ip_idle_timeout = 10
        self.ip_hard_timeout = 30
        
        # Monitor thread
        self.monitor_thread = hub.spawn(self._monitor)
        
        self.logger.info("="*70)
        self.logger.info("SDN Controller Started")
        self.logger.info("="*70)
    
    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        """Handle switch connection"""
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        dpid = datapath.id

        self.logger.info(f"Switch {dpid} connected")

        # Install table-miss flow: send all unmatched packets to controller
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER,
                                          ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(datapath, 0, match, actions, 
                     idle_timeout=0, hard_timeout=0)
        
        # Initialize MAC table for this switch
        self.mac_to_port.setdefault(dpid, {})
        
        self.logger.info(f"Switch {dpid} configured - table-miss flow installed")

    def add_flow(self, datapath, priority, match, actions, 
                 idle_timeout=10, hard_timeout=30):
        """Add flow entry to switch"""
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        
        mod = parser.OFPFlowMod(
            datapath=datapath,
            priority=priority,
            match=match,
            instructions=inst,
            idle_timeout=idle_timeout,
            hard_timeout=hard_timeout
        )
        datapath.send_msg(mod)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        """Handle packets sent to controller"""
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']
        dpid = datapath.id

        # Parse packet
        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]

        # Ignore LLDP
        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            return

        dst = eth.dst
        src = eth.src

        # Statistics
        self.stats['packets_to_controller'] += 1
        
        # Track packet type
        if eth.ethertype == ether_types.ETH_TYPE_ARP:
            self.stats['arp_packets'] += 1
        elif eth.ethertype == ether_types.ETH_TYPE_IP:
            self.stats['ip_packets'] += 1

        # Learn source MAC address
        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src] = in_port

        # Determine output port
        if dst in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst]
        else:
            out_port = ofproto.OFPP_FLOOD

        actions = [parser.OFPActionOutput(out_port)]

        # Install flow if we know destination (not flooding)
        if out_port != ofproto.OFPP_FLOOD:
            # Different timeouts for ARP vs IP
            if eth.ethertype == ether_types.ETH_TYPE_ARP:
                # ARP: long timeout, always install
                match = parser.OFPMatch(
                    in_port=in_port,
                    eth_type=ether_types.ETH_TYPE_ARP,
                    eth_dst=dst,
                    eth_src=src
                )
                self.add_flow(datapath, 2, match, actions,
                             idle_timeout=self.arp_idle_timeout,
                             hard_timeout=self.arp_hard_timeout)
                self.stats['flow_installations'] += 1
                
            elif eth.ethertype == ether_types.ETH_TYPE_IP:
                # IP: short timeout, install flow
                match = parser.OFPMatch(
                    in_port=in_port,
                    eth_type=ether_types.ETH_TYPE_IP,
                    eth_dst=dst,
                    eth_src=src
                )
                self.add_flow(datapath, 1, match, actions,
                             idle_timeout=self.ip_idle_timeout,
                             hard_timeout=self.ip_hard_timeout)
                self.stats['flow_installations'] += 1

        # Send packet out
        data = None
        if msg.buffer_id == ofproto.OFP_NO_BUFFER:
            data = msg.data

        out = parser.OFPPacketOut(
            datapath=datapath,
            buffer_id=msg.buffer_id,
            in_port=in_port,
            actions=actions,
            data=data
        )
        datapath.send_msg(out)
        self.stats['packets_forwarded'] += 1

    def _monitor(self):
        """Monitor thread - print stats every 10 seconds"""
        while True:
            hub.sleep(10)
            self._print_stats()

    def _print_stats(self):
        """Print statistics"""
        self.logger.info("="*70)
        self.logger.info("CONTROLLER STATISTICS")
        self.logger.info("="*70)
        self.logger.info(f"Packets to controller:  {self.stats['packets_to_controller']}")
        self.logger.info(f"Packets forwarded:      {self.stats['packets_forwarded']}")
        self.logger.info(f"Flow installations:     {self.stats['flow_installations']}")
        self.logger.info(f"ARP packets:            {self.stats['arp_packets']}")
        self.logger.info(f"IP packets:             {self.stats['ip_packets']}")
        self.logger.info("="*70)

    def save_stats(self):
        """Save statistics to file"""
        self.stats['end_time'] = datetime.now().isoformat()
        filename = 'controller_stats.json'
        with open(filename, 'w') as f:
            json.dump(self.stats, f, indent=2)
        self.logger.info(f"Statistics saved to {filename}")