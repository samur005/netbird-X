package grpc

import (
	"context"
	"crypto/x509"
	"fmt"
	"runtime"
	"time"

	"github.com/cenkalti/backoff/v4"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials"
	"google.golang.org/grpc/keepalive"

	"github.com/netbirdio/netbird/client/net/connectproxy"
	"github.com/netbirdio/netbird/shared/rwxorigin"
	"github.com/netbirdio/netbird/util/embeddedroots"
)

// Backoff returns a backoff configuration for gRPC calls
func Backoff(ctx context.Context) backoff.BackOff {
	b := backoff.NewExponentialBackOff()
	b.MaxElapsedTime = 10 * time.Second
	b.Clock = backoff.SystemClock
	return backoff.WithContext(b, ctx)
}

// CreateConnection creates a gRPC client connection with the appropriate transport options.
// The component parameter specifies the WebSocket proxy component path (e.g., "/management", "/signal").
func CreateConnection(ctx context.Context, addr string, tlsEnabled bool, component string, extraOpts ...grpc.DialOption) (*grpc.ClientConn, error) {
	policy, err := rwxorigin.FromEnvironment()
	if err != nil { return nil, err }
	if runtime.GOOS != "linux" || (component != "/management" && component != "/signal") {
		return nil, fmt.Errorf("fixed-origin control component unsupported")
	}
	if connectproxy.Configured() {
		return nil, fmt.Errorf("fixed-origin proof does not support a configured proxy")
	}
	if err := policy.CheckGRPC(addr, tlsEnabled); err != nil { return nil, err }
	certPool, err := x509.SystemCertPool()
	if err != nil || certPool == nil { certPool = embeddedroots.Get() }
	transportOption := grpc.WithTransportCredentials(credentials.NewTLS(policy.TLS(certPool)))

	connCtx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()

	opts := []grpc.DialOption{
		transportOption,
		WithCustomDialer(tlsEnabled, component),
		grpc.WithBlock(),
		grpc.WithKeepaliveParams(keepalive.ClientParameters{
			Time:    KeepaliveTime(),
			Timeout: keepaliveTimeout,
		}),
	}
	opts = append(opts, extraOpts...)
	opts = append(opts, transportOption, grpc.WithAuthority(policy.Host()))

	conn, err := grpc.DialContext(connCtx, "passthrough:///"+policy.Authority(), opts...)
	if err != nil {
		return nil, fmt.Errorf("dial context: %w", err)
	}

	return conn, nil
}
