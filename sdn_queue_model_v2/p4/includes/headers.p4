/* Headers and metadata definitions */

#ifndef _HEADERS_P4_
#define _HEADERS_P4_

/* Standard Ethernet header */
header ethernet_t {
    bit<48> dstAddr;
    bit<48> srcAddr;
    bit<16> etherType;
}

/* IPv4 header (for ICMP traffic) */
header ipv4_t {
    bit<4>  version;
    bit<4>  ihl;
    bit<8>  diffserv;
    bit<16> totalLen;
    bit<16> identification;
    bit<3>  flags;
    bit<13> fragOffset;
    bit<8>  ttl;
    bit<8>  protocol;
    bit<16> hdrChecksum;
    bit<32> srcAddr;
    bit<32> dstAddr;
}

/* ICMP header */
header icmp_t {
    bit<8>  type;
    bit<8>  code;
    bit<16> checksum;
    bit<16> identifier;
    bit<16> seqNum;
}

/* Custom metadata for tracking packet processing */
struct metadata_t {
    bit<9>  ingress_port;
    bit<9>  egress_port;
    bit<48> ingress_timestamp;
    bit<8>  current_table;      // Track which table (1-6: I1,I2,I3,E1,E2,E3)
    bit<8>  processing_phase;   // 0=ingress, 1=egress
    bit<1>  egress_flag;        // Set when packet should go to egress pipeline
    bit<1>  table_hit;          // 1=hit, 0=miss
    bit<8>  table_action;       // Action taken at current table
}

/* Complete headers structure */
struct headers_t {
    ethernet_t ethernet;
    ipv4_t     ipv4;
    icmp_t     icmp;
}

/* Constants */
const bit<16> ETHERTYPE_IPV4 = 0x0800;
const bit<8>  IPPROTO_ICMP = 1;

/* CPU port for controller communication */
#define CPU_PORT 255

/* Action codes for tracking */
const bit<8> ACTION_FORWARD_NEXT_TABLE = 1;
const bit<8> ACTION_FORWARD_TO_EGRESS = 2;
const bit<8> ACTION_FORWARD_TO_PORT = 3;
const bit<8> ACTION_DROP = 4;
const bit<8> ACTION_TO_CONTROLLER = 5;

#endif