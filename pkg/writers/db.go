package writers

import (
	"sync"

	"github.com/sensepost/gowitness/internal/islazy"
	"github.com/sensepost/gowitness/pkg/database"
	"github.com/sensepost/gowitness/pkg/log"
	"github.com/sensepost/gowitness/pkg/models"
	"gorm.io/gorm"
)

var hammingThreshold = 10

// DbWriter is a Database writer
type DbWriter struct {
	URI           string
	conn          *gorm.DB
	mutex         sync.RWMutex  // Changed to RWMutex for concurrent reads
	hammingGroups []islazy.HammingGroup
}

// NewDbWriter initialises a database writer
func NewDbWriter(uri string, debug bool) (*DbWriter, error) {
	c, err := database.Connection(uri, false, debug)
	if err != nil {
		return nil, err
	}

	return &DbWriter{
		URI:           uri,
		conn:          c,
		mutex:         sync.RWMutex{},
		hammingGroups: []islazy.HammingGroup{},
	}, nil
}

// Write results to the database
func (dw *DbWriter) Write(result *models.Result) error {
	// Assign Group ID based on PerceptionHash
	// (locking is handled inside AssignGroupID)
	groupID, err := dw.AssignGroupID(result.PerceptionHash)
	if err == nil {
		result.PerceptionHashGroupId = groupID
	} else {
		// if we couldn't get a perception hash, thats okay. maybe the
		// screenshot failed.
		log.Debug("could not get group id for perception hash", "hash", result.PerceptionHash)
	}

	// MySQL can handle concurrent writes, no mutex needed here
	return dw.conn.Create(result).Error
}

// AssignGroupID assigns a PerceptionHashGroupId based on Hamming distance
func (dw *DbWriter) AssignGroupID(perceptionHashStr string) (uint, error) {
	// Parse the incoming perception hash
	parsedHash, err := islazy.ParsePerceptionHash(perceptionHashStr)
	if err != nil {
		return 0, err
	}

	// First, try to find existing group with read lock (allows concurrent reads)
	dw.mutex.RLock()
	for _, group := range dw.hammingGroups {
		dist, err := islazy.HammingDistance(parsedHash, group.Hash)
		if err != nil {
			dw.mutex.RUnlock()
			return 0, err
		}

		if dist <= hammingThreshold {
			groupID := group.GroupID
			dw.mutex.RUnlock()
			return groupID, nil
		}
	}
	dw.mutex.RUnlock()

	// No matching group found; need to create new group with write lock
	dw.mutex.Lock()
	defer dw.mutex.Unlock()

	// Double-check: another thread might have added it while we were waiting for lock
	for _, group := range dw.hammingGroups {
		dist, err := islazy.HammingDistance(parsedHash, group.Hash)
		if err != nil {
			return 0, err
		}

		if dist <= hammingThreshold {
			return group.GroupID, nil
		}
	}

	// Still not found, create new group
	var maxGroupID uint
	err = dw.conn.Model(&models.Result{}).
		Select("COALESCE(MAX(perception_hash_group_id), 0)").
		Scan(&maxGroupID).Error
	if err != nil {
		return 0, err
	}
	nextGroupID := maxGroupID + 1

	// Add the new group to in-memory cache
	newGroup := islazy.HammingGroup{
		GroupID: nextGroupID,
		Hash:    parsedHash,
	}
	dw.hammingGroups = append(dw.hammingGroups, newGroup)

	return nextGroupID, nil
}
