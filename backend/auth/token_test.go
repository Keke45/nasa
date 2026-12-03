package auth

import (
	"testing"
	"time"
)

func TestSignParseRoundTrip(t *testing.T) {
	claims := Claims{
		Sub:         "alex",
		Role:        "ASTRONAUT",
		AstronautID: "AST-001",
		Exp:         time.Now().Add(time.Hour).Unix(),
	}

	token, err := Sign("test-secret", claims)
	if err != nil {
		t.Fatal(err)
	}

	parsed, err := Parse("test-secret", token)
	if err != nil {
		t.Fatal(err)
	}

	if parsed.Sub != claims.Sub ||
		parsed.Role != claims.Role ||
		parsed.AstronautID != claims.AstronautID {
		t.Fatalf("unexpected claims: %+v", parsed)
	}
}

func TestParseRejectsWrongSecret(t *testing.T) {
	token, err := Sign("test-secret", Claims{
		Sub: "admin",
		Exp: time.Now().Add(time.Hour).Unix(),
	})
	if err != nil {
		t.Fatal(err)
	}

	if _, err := Parse("other-secret", token); err == nil {
		t.Fatal("expected signature verification to fail")
	}
}

func TestParseRejectsExpiredToken(t *testing.T) {
	token, err := Sign("test-secret", Claims{
		Sub: "admin",
		Exp: time.Now().Add(-time.Minute).Unix(),
	})
	if err != nil {
		t.Fatal(err)
	}

	if _, err := Parse("test-secret", token); err == nil {
		t.Fatal("expected expired token to be rejected")
	}
}
