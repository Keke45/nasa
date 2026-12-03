package auth

import (
	"database/sql"
	"log"
	"strings"

	"golang.org/x/crypto/bcrypt"
)

const (
	DefaultAdminUsername = "admin"
	DefaultAdminPassword = "ChangeMe123!"
)

// SeedPersonnel creates the first personnel account so someone can log in and
// register astronauts. It is a no-op once any personnel account exists.
func SeedPersonnel(db *sql.DB, username, password string) error {
	var count int
	if err := db.QueryRow(
		"SELECT COUNT(*) FROM users WHERE role = 'PERSONNEL'",
	).Scan(&count); err != nil {
		return err
	}
	if count > 0 {
		return nil
	}

	if strings.TrimSpace(username) == "" {
		username = DefaultAdminUsername
	}
	if password == "" {
		password = DefaultAdminPassword
	}

	hash, err := bcrypt.GenerateFromPassword(
		[]byte(password),
		bcrypt.DefaultCost,
	)
	if err != nil {
		return err
	}

	_, err = db.Exec(`
		INSERT INTO users (username, password_hash, role, astronaut_id)
		VALUES (?, ?, 'PERSONNEL', NULL)`,
		username,
		string(hash),
	)
	if err != nil {
		return err
	}

	log.Printf(
		"seeded personnel account %q; change ADMIN_PASSWORD before real use",
		username,
	)
	return nil
}
