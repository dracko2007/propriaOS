// Servidor DHCP minimo SO PARA O TESTE do Wi-Fi do Terminal
// (porte fiel do dhcp-teste.py das builds 101-110: o live nao
// tem udhcpd nem Python - num uso real, quem da DHCP e o
// roteador do usuario). Escuta DISCOVER/REQUEST na wlan1
// (o AP falso, mac80211_hwsim) e oferece sempre
// 192.168.77.10 com gateway/DNS 192.168.77.1.
// Compilado estatico no host: gcc -static -O2 -o dhcp-teste
// dhcp-teste.c - entra SO na imagem de teste (ovl-teste).
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <errno.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <net/if.h>

#define IFACE "wlan1"
#define SRV "192.168.77.1"
#define OFERTA "192.168.77.10"

int main(void) {
    int s = socket(AF_INET, SOCK_DGRAM, 0);
    if (s < 0) { perror("socket"); return 1; }
    int um = 1;
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &um, sizeof(um));
    setsockopt(s, SOL_SOCKET, SO_BROADCAST, &um, sizeof(um));
    setsockopt(s, SOL_SOCKET, SO_BINDTODEVICE, IFACE, strlen(IFACE) + 1);
    struct sockaddr_in a;
    memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_port = htons(67);
    a.sin_addr.s_addr = INADDR_ANY;
    if (bind(s, (struct sockaddr *)&a, sizeof(a)) < 0) {
        perror("bind"); return 1;
    }
    printf("dhcp-teste ouvindo em %s\n", IFACE);
    fflush(stdout);
    unsigned char buf[2048], pkt[2048];
    for (;;) {
        ssize_t n = recvfrom(s, buf, sizeof(buf), 0, NULL, NULL);
        if (n < 240) continue;
        unsigned htype = buf[1], hlen = buf[2];
        unsigned xid;
        memcpy(&xid, buf + 4, 4);
        unsigned char *chaddr = buf + 28;
        unsigned char *cookie = buf + 236;
        int mtype = 0;
        for (int i = 240; i + 1 < n; ) {
            if (buf[i] == 255) break;
            if (buf[i] == 0) { i += 1; continue; }
            if (buf[i] == 53) mtype = buf[i + 2];
            i += 2 + buf[i + 1];
        }
        int resp;
        if (mtype == 1) resp = 2;        /* OFFER */
        else if (mtype == 3) resp = 5;   /* ACK */
        else continue;
        int p = 0;
        pkt[p++] = 2; pkt[p++] = htype; pkt[p++] = hlen; pkt[p++] = 0;
        memcpy(pkt + p, &xid, 4); p += 4;
        pkt[p++] = 0; pkt[p++] = 0; pkt[p++] = 0; pkt[p++] = 0;
        struct in_addr ia;
        inet_aton("0.0.0.0", &ia); memcpy(pkt + p, &ia, 4); p += 4;
        inet_aton(OFERTA, &ia);    memcpy(pkt + p, &ia, 4); p += 4;
        inet_aton(SRV, &ia);       memcpy(pkt + p, &ia, 4); p += 4;
        inet_aton("0.0.0.0", &ia); memcpy(pkt + p, &ia, 4); p += 4;
        memcpy(pkt + p, chaddr, 16); p += 16;
        memset(pkt + p, 0, 64); p += 64;
        memset(pkt + p, 0, 128); p += 128;
        memcpy(pkt + p, cookie, 4); p += 4;
        pkt[p++] = 53; pkt[p++] = 1; pkt[p++] = resp;
        pkt[p++] = 54; pkt[p++] = 4; inet_aton(SRV, &ia); memcpy(pkt + p, &ia, 4); p += 4;
        pkt[p++] = 51; pkt[p++] = 4;
        pkt[p++] = 0; pkt[p++] = 0; pkt[p++] = 0x0e; pkt[p++] = 0x10; /* 3600 */
        pkt[p++] = 1; pkt[p++] = 4; inet_aton("255.255.255.0", &ia); memcpy(pkt + p, &ia, 4); p += 4;
        pkt[p++] = 3; pkt[p++] = 4; inet_aton(SRV, &ia); memcpy(pkt + p, &ia, 4); p += 4;
        pkt[p++] = 6; pkt[p++] = 4; inet_aton(SRV, &ia); memcpy(pkt + p, &ia, 4); p += 4;
        pkt[p++] = 28; pkt[p++] = 4; inet_aton("192.168.77.255", &ia); memcpy(pkt + p, &ia, 4); p += 4;
        pkt[p++] = 255;
        struct sockaddr_in d;
        memset(&d, 0, sizeof(d));
        d.sin_family = AF_INET;
        d.sin_port = htons(68);
        inet_aton("255.255.255.255", &d.sin_addr);
        sendto(s, pkt, p, 0, (struct sockaddr *)&d, sizeof(d));
        printf("respondi tipo %d\n", resp);
        fflush(stdout);
    }
    return 0;
}
