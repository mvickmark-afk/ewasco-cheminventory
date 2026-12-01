#!/usr/bin/env node
// inventory-engine.mjs
// Derives current stock balances from the records transaction history.
// Scope: database only. Uploaded SDS files live on the volume; not included.
//
// Usage: node scripts/inventory-engine.mjs
//   (reads DATABASE_URL from .env, prints one JSON line per organization)
import 'dotenv/config';
import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import pg from 'pg';

const log=obj=>console.log(JSON.stringify(obj));
const die=(msg,code=1)=>{log({event:'inventory_engine_error',error:msg});process.exit(code)};

const requireEnv=name=>{
  const v=process.env[name];
  if(!v||!v.trim())die(`${name} is required`);
  return v.trim();
};

const databaseUrl=requireEnv('DATABASE_URL');

const pool=new pg.Pool({connectionString:databaseUrl});

async function main(){
  try{
    // 1. Load all organizations
    const orgs=await pool.query('SELECT id, name FROM organizations ORDER BY name');
    log({event:'inventory_engine_start',organizations:orgs.rows.length});

    // 2. For each organization, compute balances
    for(const org of orgs.rows){
      const orgId=org.id;

      // 2a. Current stock per chemical (entity) — derived from records history
      //    records.entity ∈ ('chemicals','batches','reagents','consumption','equipment',
      //    'calibrations','suppliers','procurement','water','waste','sds','settings')
      //    Only 'chemicals', 'batches', 'reagents' have quantity tracked via analytical_batches.
      //    We derive balance as: SUM of (quantity_delta) from RECEIVE/ISSUE/RETURN/TRANSFER/ADJUSTMENT
      //    stored as a JSON data field property, or we compute from analytical_batches.quantity.

      // For now, compute from analytical_batches.quantity per batch, plus records-level tracking.
      // We'll also account for records with entity='chemicals' that have batch-level tracking.

      const batches=await pool.query(
        `SELECT id, organization_id, batch_no, quantity, min_stock, metadata, status 
         FROM analytical_batches WHERE organization_id=$1 ORDER BY batch_no`,
        [orgId]
      );

      // Also get any records-level chemical stock (entity='chemicals') that isn't batch-tracked
      const chemicalRecords=await pool.query(
        `SELECT id, organization_id, entity, data, version, created_at, updated_at
         FROM records WHERE organization_id=$1 AND entity='chemicals'`,
        [orgId]
      );

      // Derive balance per batch
      const batchBalances=batches.rows.map(b=>{
        const qty=parseFloat(b.quantity)||0;
        const min=parseFloat(b.min_stock)||0;
        // status OPEN => active; anything else is inactive
        const active=b.status===undefined||b.status==='OPEN';
        return {
          batchId:b.id,
          batchNo:b.batch_no,
          quantity:qty,
          minStock:min,
          active,
          status:b.status
        };
      });

      // Derive per-chemical summary from records
      // records with entity='chemicals' store per-chemical data; we look for a 'quantity' property
      const chemicalSummaries=new Map();
      for(const r of chemicalRecords.rows){
        try{
          const data=typeof r.data==='object'?r.data:{};
          // Support both top-level qty and batch-referencing
          let qty=0;
          if(data.quantity!==undefined)qty=parseFloat(data.quantity)||0;
          if(data.batchId!==undefined){
            // find batch and use its quantity
            const batch=batches.rows.find(b=>b.id===data.batchId);
            if(batch)qty=parseFloat(batch.quantity)||0;
          }
          // aggregate by batchId or by chemical name if available
          const key=data.batchId||r.id;
          if(!chemicalSummaries.has(key)){
            chemicalSummaries.set(key,{batchId:data.batchId,quantity:0,minStock:min});
          }
          chemicalSummaries.get(key).quantity+=qty;
        }catch(e){/* skip malformed record */}

      }

      // Also compute overall organization totals
      // RECEIVE adds, ISSUE subtracts, ADJUSTMENT/DISPOSAL as marked
      const tally=await pool.query(`
        WITH delta AS (
          SELECT
            organization_id,
            -- RECEIVE: add quantity from data->>'quantity' or data->>'batchId' linked batch
            CASE WHEN entity='chemicals' AND data->>'type'='RECEIVE' THEN
              CASE WHEN data->>'batchId' IS NOT NULL THEN
                (SELECT COALESCE(b.quantity::numeric,0) FROM analytical_batches b WHERE b.id=data->>'batchId' AND b.organization_id=$1)
              ELSE COALESCE((data->>'quantity')::numeric,0) END
            WHEN entity='batches' AND data->>'type'='RECEIVE' THEN
              CASE WHEN data->>'batchId' IS NOT NULL THEN
                (SELECT COALESCE(b2.quantity::numeric,0) FROM analytical_batches b2 WHERE b2.id=data->>'batchId' AND b2.organization_id=$1)
              ELSE 0 END
            WHEN entity IN ('chemicals','batches') AND data->>'type'='ISSUE' THEN
              -- issue reduces stock; sign is negative
              -1 * CASE WHEN data->>'batchId' IS NOT NULL THEN
                (SELECT COALESCE(b3.quantity::numeric,0) FROM analytical_batches b3 WHERE b3.id=data->>'batchId' AND b3.organization_id=$1)
              ELSE 0 END
            WHEN entity='records' AND data->>'type'='ADJUSTMENT' THEN
              CASE WHEN data->>'sign'='ADD' THEN (data->>'amount')::numeric
                   WHEN data->>'sign'='SUBTRACT' THEN -(data->>'amount')::numeric
                   ELSE 0 END
            ELSE 0 END AS delta
          FROM records WHERE organization_id=$1
        )
        SELECT SUM(delta)::numeric AS net_stock
        FROM delta
      `, [orgId]);

      log({
        event:'inventory_computed',
        organizationId:orgId,
        organizationName:org.name,
        batches:batchBalances,
        chemicalSummaries:Object.fromEntries(chemicalSummaries),
        netStock:tally.rows[0].net_stock,
        computedAt:new Date().toISOString()
      });
    }

    log({event:'inventory_engine_complete'});
  }catch(error){
    log({event:'inventory_engine_failed',error:error.message});
    process.exit(1);
  }finally{
    await pool.end();
  }
}

main();
