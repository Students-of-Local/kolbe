# Verify a post-quantum migration

Map each client, intermediary, TLS termination point, internal hop, archive, release signer and verifier. Record its owner, exact library version, retention window, trust roots, next upgrade, permitted policy and tested rollback. Prioritize long-lived sensitive data and devices whose trust roots are hard to replace.

[NIST's standards](https://csrc.nist.gov/projects/post-quantum-cryptography) distinguish ML-KEM for key establishment from ML-DSA and SLH-DSA for signatures. Use the platform's maintained protocol and approved configurations. A hybrid TLS session says nothing about a CDN's next hop, stored ciphertext or the signature on a release. Never invent a combiner, silently fall back or mark a system protected based on an advertised algorithm.

For transport, log only the negotiated version, group, authentication outcome, timing and test identifier. Check both peers. Run a positive control before interpreting a refusal. Test fresh and resumed sessions separately, including the slow path, large handshakes, fragmentation and constrained links. Measure p50 and p95 over comparable samples before and after. Recheck application data and certificate verification. Record missing library support as untested.

## Rehearse locally

Save this example as `transport.go`. Run `GOTOOLCHAIN=local GOPROXY=off go run transport.go` with a local Go 1.26 toolchain. The [standard library](https://pkg.go.dev/crypto/tls) and [test server](https://pkg.go.dev/net/http/httptest) use loopback and test credentials. Each run tries strict hybrid, explicitly permitted legacy, incompatible groups and a return to hybrid. It expects two hybrid successes, one legacy success and one handshake refusal. A timeout, certificate error or unsupported group is a failed exercise. One loopback timing includes the local request and cannot predict fleet latency.

```go
package main

import (
	"crypto/tls"
	"fmt"
	"io"
	"log"
	"net/http"
	"net/http/httptest"
	"time"
)

func trial(server, client []tls.CurveID, want tls.CurveID) {
	s := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, r.TLS.CurveID)
	}))
	s.Config.ErrorLog = log.New(io.Discard, "", 0)
	s.TLS = &tls.Config{MinVersion: tls.VersionTLS13, CurvePreferences: server}
	s.StartTLS()
	defer s.Close()
	c := s.Client()
	c.Timeout = 3 * time.Second
	t := c.Transport.(*http.Transport)
	t.TLSClientConfig.MinVersion = tls.VersionTLS13
	t.TLSClientConfig.CurvePreferences = client
	t.DisableKeepAlives = true
	start := time.Now()
	r, err := c.Get(s.URL)
	if err != nil {
		if want == 0 && err.Error() == "Get \""+s.URL+"\": remote error: tls: handshake failure" {
			fmt.Println("No shared group. Handshake refused.")
			return
		}
		panic(err)
	}
	defer r.Body.Close()
	body, err := io.ReadAll(r.Body)
	if err != nil || r.StatusCode != 200 || r.TLS.Version != tls.VersionTLS13 ||
		len(r.TLS.VerifiedChains) == 0 || r.TLS.DidResume || r.TLS.CurveID != want || string(body) != want.String() {
		panic("unexpected TLS result")
	}
	fmt.Println(r.TLS.CurveID, time.Since(start))
}
func main() {
	pq := []tls.CurveID{tls.X25519MLKEM768}
	old := []tls.CurveID{tls.X25519}
	both := []tls.CurveID{tls.X25519MLKEM768, tls.X25519}
	trial(pq, pq, pq[0])
	trial(both, old, old[0])
	trial(pq, old, 0)
	trial(both, pq, pq[0])
}
```

For signatures, inventory readers first. Use the established release format and approved verifier policy. Test accepted and refused fixtures, a modified artifact, absent required signature, wrong key, expired metadata and rollback to an older version. Preserve existing checks during an authorized staged rollout. Keep strict clients strict. If a required path fails, stop promotion and return to a previously verified compatible build without resetting preferences or lowering trust requirements.
