package auth

import (
	"database/sql"
	"encoding/json"
	"errors"
	"net/http"
	"strings"
	"time"

	"golang.org/x/crypto/bcrypt"
)

type loginRequest struct {
	Username string `json:"username"`
	Password string `json:"password"`
}

type loginUser struct {
	Username    string `json:"username"`
	Role        string `json:"role"`
	AstronautID string `json:"astronaut_id,omitempty"`
}

type loginResponse struct {
	Token     string    `json:"token"`
	User      loginUser `json:"user"`
	ExpiresAt int64     `json:"expires_at"`
}

func LoginHandler(
	db *sql.DB,
	secret string,
	ttl time.Duration,
) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			writeJSONError(w, http.StatusMethodNotAllowed, "method not allowed")
			return
		}

		var request loginRequest
		if err := json.NewDecoder(r.Body).Decode(&request); err != nil ||
			strings.TrimSpace(request.Username) == "" ||
			request.Password == "" {
			writeJSONError(
				w,
				http.StatusBadRequest,
				"username and password are required",
			)
			return
		}

		var passwordHash, role string
		var astronautID sql.NullString
		err := db.QueryRow(`
			SELECT u.password_hash, u.role, a.astronaut_id
			FROM users u
			LEFT JOIN astronauts a ON a.id = u.astronaut_id
			WHERE u.username = ?`,
			strings.TrimSpace(request.Username),
		).Scan(&passwordHash, &role, &astronautID)
		if err != nil {
			if errors.Is(err, sql.ErrNoRows) {
				writeJSONError(w, http.StatusUnauthorized, "invalid credentials")
				return
			}
			writeJSONError(w, http.StatusInternalServerError, "login failed")
			return
		}

		if err := bcrypt.CompareHashAndPassword(
			[]byte(passwordHash),
			[]byte(request.Password),
		); err != nil {
			writeJSONError(w, http.StatusUnauthorized, "invalid credentials")
			return
		}

		if ttl <= 0 {
			ttl = 12 * time.Hour
		}
		expiresAt := time.Now().Add(ttl).Unix()
		claims := Claims{
			Sub:         request.Username,
			Role:        role,
			AstronautID: astronautID.String,
			Exp:         expiresAt,
		}

		token, err := Sign(secret, claims)
		if err != nil {
			writeJSONError(
				w,
				http.StatusInternalServerError,
				"could not create session",
			)
			return
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(loginResponse{
			Token: token,
			User: loginUser{
				Username:    request.Username,
				Role:        role,
				AstronautID: astronautID.String,
			},
			ExpiresAt: expiresAt,
		})
	}
}

func MeHandler() http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			writeJSONError(w, http.StatusMethodNotAllowed, "method not allowed")
			return
		}

		claims, ok := ClaimsFromContext(r.Context())
		if !ok {
			writeJSONError(w, http.StatusUnauthorized, "authentication required")
			return
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(loginUser{
			Username:    claims.Sub,
			Role:        claims.Role,
			AstronautID: claims.AstronautID,
		})
	}
}
