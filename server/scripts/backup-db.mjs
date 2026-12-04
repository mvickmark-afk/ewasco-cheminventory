#!/usr/bin/env node
// Creates a verified PostgreSQL backup, writes a manifest with checksums, then
// prunes old dumps by retention count.
//
// Scope: the database only. Uploaded SDS / controlled-document bytes live on the
// uploads volume and must be backed up separately; see
// docs/engineering/BACKUP_AND_RESTORE.md.
import 'dotenv/config';
import crypto from 'node:crypto';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import {spawn} from 'node:child_process';

const FORMAT_VERSION=2;
const SCRIPT='backup-db';
const log=obj=>console.log(JSON.stringify(obj));
const die=(message,code=1)=>{log({event:'backup_failed',script:SCRIPT,error:message});process.exit(code)};
const requireEnv=name=>{
  const value=process.env[name];
  if(!value||!value.trim())die(`${name} is required`);
  return value.trim();
};

const run=(binary,args)=>
  new Promise((resolve,reject)=>{
    const child=spawn(binary,args,{env:process.env,stdio:['ignore','pipe','pipe'],windowsHide:true});
    let stdout='',stderr='';
    child.stdout.on('data',chunk=>{stdout+=chunk});
    child.stderr.on('data',chunk=>{stderr+=chunk});
    child.on('error',reject);
    child.on('close',code=>resolve({code,stdout,stderr}));
  });

const exe=name=>process.platform==='win32'?`${name}.exe`:name;

// A client binary older than the server major version refuses to run, so allow
// an explicit directory (e.g. a matching postgres:N-alpine client) to win over PATH.
const resolveBinary=name=>{
  const dir=process.env.PG_BIN_DIR;
  if(dir){
    const candidate=path.join(dir,exe(name));
    if(fs.existsSync(candidate))return candidate;
  }
  return exe(name);
};

// Credentials travel in the environment, never in argv, so they stay out of
// process listings, shell history and container logs.
const connectionEnv=url=>{
  const parsed=new URL(url);
  const env={
    PGHOST:parsed.hostname,
    PGPORT:parsed.port||'5432',
    PGUSER:decodeURIComponent(parsed.username),
    PGDATABASE:decodeURIComponent(parsed.pathname.slice(1))
  };
  if(parsed.password)env.PGPASSWORD=decodeURIComponent(parsed.password);
  const sslmode=parsed.searchParams.get('sslmode');
  if(sslmode)env.PGSSLMODE=sslmode;
  return env;
};

const sha256File=file=>
  new Promise((resolve,reject)=>{
    const hash=crypto.createHash('sha256');
    fs.createReadStream(file)
      .on('error',reject)
      .on('data',chunk=>hash.update(chunk))
      .on('end',()=>resolve(hash.digest('hex')));
  });

const writeAtomic=async(file,contents)=>{
  const temp=`${file}.tmp`;
  await fsp.writeFile(temp,contents);
  await fsp.rename(temp,file);
};

// Inventory every uploaded file referenced by sds_versions for the backed-up
// database and copy the bytes into the backup directory beside the dump, so a
// restore can be proven against real file content rather than schema alone.
const collectUploadedFiles=async()=>{
  const entries=[];
  const files=await pool.query(
    `SELECT organization_id, sds_id, version, file_name, mime, size, stored_name, sha256 FROM sds_versions ORDER BY organization_id, sds_id, version`
  );
  for(const row of files.rows){
    const size=Number(row.size);
    const abs=path.join(uploadsDir,row.stored_name);
    const relative=path.relative(uploadsDir,row.stored_name).split(path.sep).join('/');
    const present=fs.existsSync(abs);
    const entry={
      organization_id:row.organization_id,
      sds_id:row.sds_id,
      version:row.version,
      file_name:row.file_name,
      mime:row.mime,
      size,
      sha256:row.sha256,
      stored_name:row.stored_name,
      source:`uploads/${relative}`,
      present
    };
    if(present){
      const dest=path.join(backupDir,`${fileName}.files`,row.stored_name);
      await fsp.mkdir(path.dirname(dest),{recursive:true});
      await fsp.copyFile(abs,dest);
      entry.copied=true;
    }
    entries.push(entry);
  }
  return entries;
};

const databaseUrl=requireEnv('DATABASE_URL');
const backupDir=path.resolve(process.env.BACKUP_DIR||path.join(process.cwd(),'backups'));
const uploadsDir=path.resolve(process.env.UPLOAD_DIR||path.join(process.cwd(),'uploads'));
const retention=Math.max(1,Number.parseInt(process.env.BACKUP_RETENTION||'7',10)||7);
const pgDump=resolveBinary('pg_dump');
const pgRestore=resolveBinary('pg_restore');

const connection=connectionEnv(databaseUrl);
const databaseName=connection.PGDATABASE;
const safeName=databaseName.replace(/[^A-Za-z0-9_-]/g,'_').slice(0,60)||'database';
const stamp=new Date().toISOString().replace(/[:.]/g,'-');
const fileName=`ewasco-${safeName}-${stamp}.dump`;
const target=path.join(backupDir,fileName);
const temp=`${target}.partial`;

await fsp.mkdir(backupDir,{recursive:true});

Object.assign(process.env,connection);

let clientVersion;
try{
  const probe=await run(pgDump,['--version']);
  if(probe.code!==0)die(`pg_dump is not runnable: ${(probe.stderr||probe.stdout).trim()}`);
  clientVersion=probe.stdout.trim();
}catch(error){
  die(`pg_dump was not found (${error.code||error.message}). Install a PostgreSQL client matching the server major version, or set PG_BIN_DIR.`);
}

log({event:'backup_started',script:SCRIPT,database:databaseName,file:fileName,client:clientVersion});

try{
  const dump=await run(pgDump,['--format=custom','--compress=9','--no-owner','--no-privileges','--file',temp]);
  if(dump.code!==0)throw new Error(`pg_dump exited ${dump.code}: ${(dump.stderr||dump.stdout).trim()}`);

  // A file can exist and still be an unusable archive; --list parses the header
  // and table of contents, so a run that produced garbage fails here instead of
  // at restore time.
  const verify=await run(pgRestore,['--list',temp]);
  if(verify.code!==0)throw new Error(`pg_restore could not read the produced archive: ${(verify.stderr||verify.stdout).trim()}`);

  const {size}=await fsp.stat(temp);
  if(size===0)throw new Error('pg_dump produced an empty archive');

  const sha256=await sha256File(temp);
  await fsp.rename(temp,target);

  const pg=await import('pg');
  const pool=new pg.default.Pool({connectionString:databaseUrl,max:1});
  let schema={migrations:null,latestVersion:null,latestAppliedAt:null};
  let serverVersion=null;
  let tableCount=null;
  try{
    const server=await pool.query('SHOW server_version');
    serverVersion=server.rows[0].server_version;
    const migrations=await pool.query('SELECT count(*)::int count FROM schema_migrations');
    schema.migrations=migrations.rows[0].count;
    const latest=await pool.query('SELECT version,applied_at FROM schema_migrations ORDER BY applied_at DESC, version DESC LIMIT 1');
    if(latest.rowCount){
      schema.latestVersion=latest.rows[0].version;
      schema.latestAppliedAt=new Date(latest.rows[0].applied_at).toISOString();
    }
    const tables=await pool.query("SELECT count(*)::int count FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'");
    tableCount=tables.rows[0].count;
  }finally{
    await pool.end();
  }

  const uploadedFiles=await collectUploadedFiles();

  // pg_dump newer than the server can emit settings the server rejects (for
  // example SET transaction_timeout on PostgreSQL 16). Surface the mismatch
  // here instead of letting it fail later during a restore.
  const majorOf=value=>{
    const match=String(value??'').match(/(\d+)(?:\.\d+)?/);
    return match?Number(match[1]):0;
  };
  const clientMajor=majorOf(clientVersion);
  const serverMajor=majorOf(serverVersion);
  const warnings=[];
  if(clientMajor&&serverMajor&&clientMajor!==serverMajor){
    warnings.push(`Client major ${clientMajor} differs from server major ${serverMajor}; this archive may not restore into this server. Point PG_BIN_DIR at a client matching the server version.`);
  }

  const manifest={
    formatVersion:FORMAT_VERSION,
    tool:`server/scripts/${SCRIPT}.mjs`,
    createdAt:new Date().toISOString(),
    file:{name:fileName,bytes:size,sha256},
    database:{name:databaseName,serverVersion,tables:tableCount},
    schema,    source:{
      gitCommit:process.env.RAILWAY_GIT_COMMIT_SHA||process.env.GIT_COMMIT||null,
      nodeEnv:process.env.NODE_ENV||null
    },
    scope:{includesDatabase:true,includesUploadedFiles:true},
    files:uploadedFiles,
    pgDumpVersion:clientVersion,
    warnings,
    restoreVerification:`node scripts/verify-backup.mjs --file ${path.join('backups',fileName)}`
  };
  await writeAtomic(`${target}.manifest.json`,`${JSON.stringify(manifest,null,2)}\n`);

  const removed=[];
  const dumps=(await fsp.readdir(backupDir))
    .filter(name=>name.startsWith(`ewasco-${safeName}-`)&&name.endsWith('.dump'))
    .map(name=>({name,file:path.join(backupDir,name)}));
  dumps.sort((a,b)=>b.name.localeCompare(a.name));
  for(const stale of dumps.slice(retention)){
    await fsp.rm(stale.file,{force:true});
    await fsp.rm(`${stale.file}.manifest.json`,{force:true});
    await fsp.rm(`${stale.file}.files`,{recursive:true,force:true});
    removed.push(stale.name);
  }

  log({
    event:'backup_completed',
    script:SCRIPT,
    database:databaseName,
    file:fileName,
    bytes:size,
    sha256,
    serverVersion,
    client:clientVersion,
    schema,
    retention,
    pruned:removed,
    warnings,
    manifest:path.basename(`${target}.manifest.json`)
  });
}catch(error){
  await fsp.rm(temp,{force:true});
  die(error.message);
}
