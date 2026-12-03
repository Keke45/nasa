package health

import (
	"math/rand"
	"time"
)

func GenerateSimulatedReading(astronautID string, scenario string) HealthReading {
	rng := rand.New(rand.NewSource(time.Now().UnixNano()))

	hr := 65 + rng.Intn(10)
	sleep := 7.5 + (rng.Float64() * 1.0)
	fatigue := 2 + rng.Intn(2)

	if scenario == "physiological_strain" {
		hr = 85 + rng.Intn(12)
		sleep = 4.5 + (rng.Float64() * 0.5)
		fatigue = 8 + rng.Intn(2)
	}

	return HealthReading{
		ID:               time.Now().Format("20060102150405") + "-sim",
		AstronautID:      astronautID,
		HeartRate:        hr,
		SystolicBP:       120 + rng.Intn(10),
		DiastolicBP:      80 + rng.Intn(8),
		BodyTemp:         36.6 + (rng.Float64() * 0.4),
		OxygenSaturation: 97.0 + (rng.Float64() * 2.5),
		SleepDuration:    sleep,
		PhysicalActivity: 30 + rng.Intn(20),
		FatigueLevel:     fatigue,
		Source:           "simulation",
		RecordedAt:       time.Now().UTC(),
	}
}
