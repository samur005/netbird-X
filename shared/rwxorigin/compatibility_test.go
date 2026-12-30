//go:build rwx_origin_lab

package rwxorigin

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"testing"
)

func TestRWXPolicyRejectsIncompleteSettings(t *testing.T) {
	for _, cfg := range []struct{ host, ip string }{
		{"", ""},
		{LabHost, ""},
		{"", LabIP},
		{LabHost, "not-an-address"},
	} {
		t.Setenv("RWX_NB_FIXED_HOST", cfg.host)
		t.Setenv("RWX_NB_FIXED_IP", cfg.ip)
		if _, err := FromEnvironment(); err == nil {
			t.Fatal("incomplete or invalid fixed endpoint accepted")
		}
	}
}

func TestRWXPolicyTLSAndRefusedDial(t *testing.T) {
	p, err := New(LabHost, LabIP)
	if err != nil {
		t.Fatal(err)
	}
	roots := x509.NewCertPool()
	cfg := p.TLS(roots)
	if cfg.ServerName != LabHost || cfg.RootCAs != roots || cfg.InsecureSkipVerify || cfg.MinVersion < tls.VersionTLS12 {
		t.Fatal("TLS identity or certificate verification weakened")
	}
	for _, request := range []struct{ network, addr string }{
		{"udp", p.Authority()},
		{"tcp6", p.Authority()},
		{"tcp", "wrong.example.net:443"},
		{"tcp", LabHost + ":80"},
	} {
		c, err := p.DialContext(context.Background(), request.network, request.addr)
		if err == nil || c != nil {
			if c != nil { c.Close() }
			t.Fatal("unapproved dial accepted")
		}
	}
}
