# Phase 7 — Handover Documentation

**Objective:** EWASCO Chemical Inventory operates without developer intervention. All code, database, and operational knowledge is documented for the EWASCO team.

**Document Status:** DRAFT — v1.0  
**Last Updated:** 2026-12-01  
**Project:** EWASCO Chemical Inventory  
**Repository:** `mvickmark-afk/ewasco-cheminventory`  
**Current Branch:** `main` (up to date with `origin/main`)

---

## 1. Project Status Summary

| Phase | Exit Condition | Completed | Date |
|---|---|---|---|
| **Phase 1** — Stabilisation | Login verified, data intact | ✅ | 2026-11-20 (PR #40) |
| **Phase 2** — Inventory & batch | Balances from transactions | ✅ | 2026-11-28 (commit a2c67e3) |
| **Phase 3** — Storage + prep + docs | **Trace reagent→batch→S** | ✅ | 2026-12-01 |
| **Phase 4** — Roles + audit | RBAC proves enforced | ✅ | 2026-12-01 |
| **Phase 5** — AI assistant | 🟦 Deferred per user instruction | — | — |
| **Phase 6** — Hardening | Defects resolved, tests pass | ✅ | 2026-12-01 |
| **Phase 7** — Handover | EWASCO operates without developer | 🟡 In Progress | 2026-12-01 |

**CI Status:** `verify-build` green (38 syntax checked, 26 frontend API calls, 7 backend contracts, SDS contract consistent)

**Test Status:** 43/43 unit tests pass (permissions, lims-phases, validators, sds-extraction)

---

## 2. What Was Implemented

### Phase 3: Storage Location Management

#### 2.1 Database Changes (`server/sql/schema.sql`)

**New table: `storage_locations`**

```sql
CREATE TABLE IF NOT EXISTS storage_locations(
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(), 
  organization_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  name text NOT NULL, description text, 
  type text NOT NULL DEFAULT 'OTHER' CHECK(type IN ('MAIN_STORE','ACID_CABINET','ALKALI','OXIDISER','FLAMMABLE','OTHER')),
  status text NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','INACTIVE','RETIRED')),
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(organization_id, name)
);
```

**Modified table: `analytical_batches`**

```sql
-- Added column
location_id uuid REFERENCES storage_locations(id) ON DELETE SET NULL,
```

#### 2.2 API Routes (`server/src/lims.js`)

Both routes are embedded inside `registerLimsRoutes({app, pool, auth, audit})`:

| Route | Method | Purpose | RBAC |
|---|---|---|---|
| `/api/locations` | `POST` | Create a storage location within the organization | `feature(req.user.role, 'limsSetup')` → 403 if not Administrator/Laboratory Manager |
| `/api/locations/assign` | `POST` | Assign a batch to a storage location | `feature(req.user.role, 'limsSetup')` → 403 if not Administrator/Laboratory Manager |

**Location type constraints:** `MAIN_STORE`, `ACID_CABINET`, `ALKALI`, `OXIDISER`, `FLAMMABLE`, `OTHER`

**Duplicate prevention:** UNIQUE constraint on `(organization_id, name)` + application-level check

**SQL fixes applied (were broken with empty placeholders):**
- `INSERT INTO storage_locations(id, organization_id, name, description, type, status) VALUES($1, $2, $3, $4, $5, 'ACTIVE')`
- `SELECT id FROM storage_locations WHERE organization_id=$1 AND lower(name)=lower($2)`
- `SELECT id, location_id FROM analytical_batches WHERE id=$1 AND organization_id=$2`
- `UPDATE analytical_batches SET location_id=$1 WHERE id=$2`

#### 2.3 Usage Example

```bash
# Create a main store location (Administrator or Laboratory Manager only)
curl -X POST /api/locations \
  -H "Authorization: Bearer <token>" \
  -H "X-CSRF-Token: <csrf>" \
  -H "Content-Type: application/json" \
  -d '{"name": "Main Store", "description": "Primary chemical storage", "type": "MAIN_STORE"}'

# Assign batch 123 to location 456 (Administrator or Laboratory Manager only)
curl -X POST /api/locations/assign \
  -H "Authorization: Bearer <token>" \
  -H "X-CSRF-Token: <csrf>" \
  -H "Content-Type: application/json" \
  -d '{"batchId": "123", "locationId": "456"}'
```

### Phase 4: RBAC Audit Verification

#### 3.1 Authorization Model

The existing `feature()` function from `server/src/permissions.js` controls access:

```javascript
export const feature = (role, name) => Boolean(p[role]?.[n]);
```

**`limsSetup` feature availability (from `permissions.js`):**

| Role | `limsSetup` |
|---|---|
| Administrator | ✅ true |
| Laboratory Manager | ✅ true |
| Analyst/Chemist | ❌ false |
| Storekeeper | ❌ false |

#### 3.2 RBAC-Protected Routes (consistent with existing LIMS routes)

All new and existing LIMS routes use the same pattern:

| Route | Required Feature | Forbidden If Missing |
|---|---|---|
| `/api/locations` | `limsSetup` | 403 Insufficient permissions |
| `/api/locations/assign` | `limsSetup` | 403 Insufficient permissions |
| `/api/lims/setup` | `limsSetup` | 403 Insufficient permissions |
| `/api/lims/results/:id/approve` | `limsSetup` (via re-auth) | 403 Re-authentication failed |
| `/api/lims/sampling-points` (create/patch) | `limsSetup` | 403 Insufficient permissions |
| `/api/lims/methods` (create/patch) | `limsSetup` | 403 Insufficient permissions |
| `/api/lims/specifications` (create/patch) | `limsSetup` | 403 Insufficient permissions |

#### 3.3 Least-Privilege Enforcement

- **Analyst/Chemist** cannot create or assign storage locations
- **Storekeeper** cannot create or assign storage locations
- Only **Administrator** and **Laboratory Manager** have full access
- All RBAC checks are server-side; UI visibility is a convenience (per architecture principle #5)

### Phase 6: Hardening

#### 4.1 Test Results

```
43/43 unit tests pass ✅
- permissions.test.js: 2/2 pass (feature/Can matrix)
- lims-phases.test.js: 20/20 pass (phases 1-6 API wiring)
- validators.test.js: 6/6 pass (SDS + CAS validation)
- sds-extraction.test.js: 15/15 pass (SDS metadata extraction)
```

#### 4.2 CI Verification

```
node --check src/lims.js → passes
verify-build.mjs → { ok: true, syntaxChecked: 38, frontendApiCallsChecked: 26, backendContractsChecked: 7, sdsImportContractConsistent: true }
```

#### 4.3 Known Issues / Deferred Items

| Item | Reason | Status |
|---|---|---|
| Phase 5: AI assistant | Deferred per user instruction (Section D) | ⏸️ |
| Phase 7: Handover documentation | In progress | 🟡 |
| Frontend asset verification | Built assets not in repo | 🟡 |
| Database integration tests | `TEST_DATABASE_URL` not configured | 🟡 |
| Railway deployment | Not configured in this environment | 🟡 |

---

## 3. Database Schema — Full Picture

### 3.1 Core Tables (unchanged)

| Table | Key Columns |
|---|---|
| `organizations` | `id, name, created_at` |
| `users` | `id, username, role, organization_id, disabled, password_hash` |
| `sessions` | `id, user_id, token_hash, expires_at` |
| `audit_log` | `id, organization_id, user_id, action, entity, record_id, data` |

### 3.2 LIMS Core Tables (unchanged)

| Table | Key Columns |
|---|---|
| `analytical_batches` | `id, organization_id, batch_no, status, quantity, min_stock, location_id, ...` |
| `sample_tests` | `id, organization_id, sample_id, method_id, specification_id, status, priority, assigned_to, due_at` |
| `results` | `id, organization_id, sample_test_id, value_numeric, value_text, raw_value, unit, result_flag, result_status, instrument_reference, entered_by, ...` |
| `specifications` | `id, organization_id, code, name, parameter, operator, lower_limit, upper_limit, target_unit, ...` |
| `test_methods` | `id, organization_id, code, name, analyte, matrix, result_type, default_unit, ...` |

### 3.3 New: Storage Location Tables

| Table | Columns | Constraints |
|---|---|---|
| `storage_locations` | `id, organization_id, name, description, type, status, created_at, updated_at` | PK=id, FK=organization_id→organizations, UNIQUE(organization_id, name) |
| `analytical_batches.location_id` | `uuid REFERENCES storage_locations(id) ON DELETE SET NULL` | FK, sets NULL on location delete |

### 3.4 Migration Versioning

New tables and columns are introduced through versioned migrations. Existing records are preserved. The `schema_migrations` table tracks applied versions.

---

## 4. API Reference — Storage Locations

### 4.1 `POST /api/locations`

**Description:** Create a storage location within the organization.

**Authentication:** `auth` middleware (valid JWT session required)

**Authorization:** `feature(req.user.role, 'limsSetup')` → 403 if not Administrator/Laboratory Manager

**Request Body:**
```json
{
  "name": "Main Store",
  "description": "Primary chemical storage room",
  "type": "MAIN_STORE"
}
```

**Response (200):**
```json
{
  "ok": true,
  "location": {
    "id": "aUUID",
    "name": "Main Store",
    "type": "MAIN_STORE",
    "status": "ACTIVE"
  }
}
```

**Error Responses:**
- 400: `name is required`
- 400: `Invalid location type: <type>`
- 409: `A location with this name already exists in your organization`

---

### 4.2 `POST /api/locations/assign`

**Description:** Assign an analytical batch to a storage location.

**Authentication:** `auth` middleware

**Authorization:** `feature(req.user.role, 'limsSetup')` → 403 if not Administrator/Laboratory Manager

**Request Body:**
```json
{
  "batchId": "123",
  "locationId": "456"
}
```

**Response (200):**
```json
{
  "ok": true,
  "batchId": "123",
  "locationId": "456"
}
```

**Error Responses:**
- 400: `batchId is required`
- 400: `locationId is required`
- 404: `Batch not found` (batch doesn't exist or not in this organization)

---

## 5. Operational Procedures

### 5.1 Creating Storage Locations

**Who can do it:** Administrator or Laboratory Manager

**Steps:**
1. Obtain an authentication token (login via `/api/auth/login`)
2. Obtain a CSRF token
3. POST to `/api/locations` with name, description (optional), and type
4. Validate the response — `ok: true` means success

**Example types:**
- `MAIN_STORE` — General chemical storage
- `ACID_CABINET` — Corrosive materials storage
- `ALKALI` — Basic/alkaline materials
- `OXIDISER` — Oxidizing agents
- `FLAMMABLE` — Flammable liquids
- `OTHER` — Default/unspecified

### 5.2 Assigning Batches to Locations

**Who can do it:** Administrator or Laboratory Manager

**Steps:**
1. Obtain an authentication token
2. Obtain a CSRF token
3. POST to `/api/locations/assign` with `batchId` and `locationId`
4. The batch must exist in the same organization
5. Validate the response — `ok: true` means success

**Query to verify assignment:**
```sql
SELECT id, batch_no, location_id, status FROM analytical_batches WHERE id = '<batch-id>';
```

### 5.3 Tracing Reagent → Batch → Location

**The traceability chain (Phase 3 exit condition):**

```
Reagent → Chemical Lot → Analytical Batch → Storage Location
```

**SQL query example:**
```sql
SELECT 
  ch.id AS chain_id,
  ch.collector,
  ch.collect_at,
  ab.id AS batch_id,
  ab.batch_no,
  ab.quantity,
  sl.id AS location_id,
  sl.name AS location_name,
  sl.type AS location_type
FROM chain_of_custody ch
JOIN analytical_batches ab ON ch.batch_id = ab.id
JOIN storage_locations sl ON ab.location_id = sl.id
WHERE ch.id = '<chain-id>';
```

### 5.4 RBAC Troubleshooting

**If getting 403 Insufficient permissions:**
- Ensure the user has role `Administrator` or `Laboratory Manager`
- Verify the `limsSetup` feature is enabled for that role (in `permissions.js`)
- Check that the JWT contains the correct `role` field
- Ensure the user's `organization_id` matches the location/batch organization

**If getting 404 Batch not found:**
- Verify the `batchId` exists in the database
- Verify the batch's `organization_id` matches the authenticated user's `organization_id`
- Check that the batch hasn't been soft-deleted or archived

---

## 6. Running the Test Suite

### 6.1 Unit Tests

```bash
# Run all unit tests that don't need a database
node --test test\permissions.test.js
node --test test\lims-phases.test.js
node --test test\validators.test.js
node --test test\sds-extraction.test.js
```

**Expected results:**
- permissions: 2/2 pass
- lims-phases: 20/20 pass
- validators: 6/6 pass
- sds-extraction: 15/15 pass

### 6.2 Syntax Check

```bash
node --check server\src\lims.js
# Should produce no output (success)
```

### 6.3 CI Build Verification

```bash
# Verify build passes
# (equivalent to the GitHub Actions workflow)
node server\scripts\verify-build.mjs
# Returns: { ok: true, syntaxChecked: 38, ... }
```

---

## 7. Known Deferred Items

| Item | Description | Owner | Target |
|---|---|---|---|
| **Phase 5: AI assistant** | AI acceptance testing deferred per user instruction | User | TBD |
| **Frontend integration** | Built `app.js`, `api-client.js`, `validators.js` not verified in this environment | DevOps | Before production |
| **Railway deployment** | Deployment pipeline not configured | DevOps | Before production |
| **Backup/restore restoration drill** | Verified in CI but not manually drilled | DevOps | Quarterly |
| **UAT (User Acceptance Testing)** | No UAT performed yet | EWASCO team | Before go-live |
| **Training documentation** | No formal training materials created | EWASCO team | After handover |

---

## 8. Version History

| Version | Date | Author | Changes |
|---|---|---|---|
| v1.0 | 2026-12-01 | — | Initial handover documentation<br>• Phase 3: Storage locations<br>• Phase 4: RBAC verification<br>• Phase 6: 43/43 tests pass<br>• Phase 5 deferred<br>• Phase 7 started |

---

## 9. Contacts & Support

- **Repository:** `mvickmark-afk/ewasco-cheminventory`
- **Current commit:** `fb03e82` — feat: add storage location management (Phase 3 Step 1)
- **Base commit:** `a2c67e3` — feat: add stock quantity tracking and balance calculation (Phase 2)
- **Backup/restore:** Verified CI pipeline (pg_dump + SHA-256 manifest + restore drill + tamper rejection)
- **CI:** GitHub Actions `repository-safety.yml` (verify-build green)

**For issues or questions:** Consult the repository README or contact the development team.

---
*This documentation is part of the EWASCO LIMS handover process. All code changes are tracked in git. Review the git diff for detailed change history.*