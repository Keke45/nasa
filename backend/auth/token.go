package auth

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"os"
	"strings"
	"time"
)

// DefaultSecret is only for local development. Production deployments must set
// AUTH_SECRET to the same value for the Go API and the intelligence engine.
const DefaultSecret = "dev-insecure-auth-secret"

// Claims is the shared bearer-token payload understood by both services.
type Claims struct {
	Sub         string `json:"sub"`
	Role        string `json:"role"`
	AstronautID string `json:"astronaut_id,omitempty"`
	Exp         int64  `json:"exp"`
}

func SecretFromEnv() string {
	if secret := strings.TrimSpace(os.Getenv("AUTH_SECRET")); secret != "" {
		return secret
	}
	return DefaultSecret
}

// Sign creates a compact, URL-safe HMAC-SHA256 token.
func Sign(secret string, claims Claims) (string, error) {
	if secret == "" {
		return "", errors.New("auth secret is empty")
	}

	payload, err := json.Marshal(claims)
	if err != nil {
		return "", err
	}

	payloadSegment := base64.RawURLEncoding.EncodeToString(payload)
	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write([]byte(payloadSegment))
	signature := base64.RawURLEncoding.EncodeToString(mac.Sum(nil))

	return payloadSegment + "." + signature, nil
}

func Parse(secret, token string) (Claims, error) {
	var claims Claims
	if secret == "" {
		return claims, errors.New("auth secret is empty")
	}

	parts := strings.Split(token, ".")
	if len(parts) != 2 {
		return claims, errors.New("malformed token")
	}

	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write([]byte(parts[0]))
	expected := base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
	if !hmac.Equal([]byte(expected), []byte(parts[1])) {
		return claims, errors.New("invalid token signature")
	}

	payload, err := base64.RawURLEncoding.DecodeString(parts[0])
	if err != nil {
		return claims, errors.New("invalid token payload")
	}
	if err := json.Unmarshal(payload, &claims); err != nil {
		return claims, errors.New("invalid token claims")
	}
	if claims.Exp == 0 || time.Now().Unix() >= claims.Exp {
		return claims, errors.New("token expired")
	}

	return claims, nil
}
