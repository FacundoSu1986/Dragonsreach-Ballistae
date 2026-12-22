"""Permit exactly the approved deltas against the delivered v27 scene and preserve every other byte.

Approved deltas:
  * PR2: ten legacy EDID renames in the city plugin;
  * v31 operator: ballesta_guardia.nif gains the guard post (nodes / shapes only);
  * v31 bastions: voladizo_{este,oeste}.nif are redesigned (own geometry, same collision recipe, vanilla decor) and
    the two STATs that use them carry matching object bounds (OBND);
  * v33 ESL: every plugin carries the light-plugin flag (0x200) in its TES4 record header (scripts/esl_flag_v33.py);
  * v33 rename (Dragonsreach Ballistae, scripts/plugin_names_v33.py): plugin and SEQ file names, the MAST names inside
    the plugins and the pluginName of the OAR conditions;
  * v33 main plugin: the QA test hall (CELL group) and its NAVI override are removed (HEDR count follows) and ten
    in-game names (FULL) lose the old brand (scripts/remove_test_hall_v33.py, scripts/rename_display_v33.py).
"""
from pathlib import Path
import json
import struct
import sys
import tempfile
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'scripts/vendor')]
from parser_esm import Plugin
import patch_plugin_v12 as P
import escritor_plugin as W
CITY='AstraAsedio_WhiterunTorres.esp'
OAR_CONFIG_PREFIX='meshes/actors/character/animations/OpenAnimationReplacer/AstraAsedioGuard/'

POST_NIF='meshes/AstraAsedio/ballesta_guardia.nif'
# v32 (hanging basket): Guardia_* (6) + Canasta_* (3) + CadenaForma_* (2) + Colgadero_herraje (1, under CTRL_ELEVACION)
# + Guia_* (2, under CTRL_GIRO_360), plus the cuirass NiAlphaProperty; see scripts/build_operador_malla.py
POST_NEW_SHAPES=14
POST_NEW_NODES=3     # OPERADOR_SOPORTE (the basket) + CADENA_I + CADENA_D

# v31 bastions (scripts/build_platforms_v31.py + decorate_platforms_v31.py + patch_voladizo_bounds_v31.py).
# Stated here on purpose, not imported from the producer: a drifting producer must trip this verifier.
VOLADIZO_NIFS={'meshes/AstraAsedio/voladizo_este.nif':'este','meshes/AstraAsedio/voladizo_oeste.nif':'oeste'}
VOLADIZO_STATS={0x04000B60:'este',0x04000B61:'oeste'}
VOLADIZO_OBND_OLD=(-280,-740,-335,280,30,130)
VOLADIZO_OBND_NEW=(-312,-740,-335,312,30,280)
VOLADIZO_DECOR_SHAPES=5      # Decor_{Estandartes,Escudos x2,Utiles x2}: banner, shields, shield rims, braziers, barrels
VOLADIZO_DECOR_TEXTURES={    # vanilla references only; nothing is shipped
    'textures\\architecture\\whiterun\\wrshields.dds','textures\\architecture\\whiterun\\wrshields_n.dds',
    'textures\\architecture\\whiterun\\wrwoodbeam02.dds','textures\\architecture\\whiterun\\wrwoodbeam02_n.dds',
    'textures\\architecture\\whiterun\\wrcitybannerinside01.dds','textures\\architecture\\whiterun\\wrcitybannerinside01_n.dds',
    'textures\\architecture\\whiterun\\wrbrazier01.dds','textures\\architecture\\whiterun\\wrbrazier01_n.dds',
    'textures\\clutter\\barrel01.dds','textures\\clutter\\barrel01_n.dds'}
SLSF1_SKINNED=1<<1
# v33 ESL (stated here, not imported from scripts/esl_flag_v33.py, for the same reason as the bastion constants).
ESL_FLAG=0x200
ESL_PLUGINS={'AstraAsedio.esp','AstraAsedio_WhiterunTorres.esp','AstraAsedio_Atalaya.esp','AstraAsedio_GuardAnim.esp'}
# v33 rename and main-plugin deltas, stated here (not imported from the producers) for the same reason.
RENAMED={'AstraAsedio.esp':'DragonsreachBallistae.esp','AstraAsedio_Atalaya.esp':'DragonsreachBallistae_Watchtower.esp',
         'AstraAsedio_WhiterunTorres.esp':'DragonsreachBallistae_WhiterunTowers.esp',
         'AstraAsedio_GuardAnim.esp':'DragonsreachBallistae_GuardAnims.esp','AstraAsedio_Puestos.esp':'DragonsreachBallistae_Outposts.esp'}
SEQ_RENAMED={'seq/AstraAsedio.seq':'seq/DragonsreachBallistae.seq','seq/AstraAsedio_GuardAnim.seq':'seq/DragonsreachBallistae_GuardAnims.seq'}
MAIN='AstraAsedio.esp'
OAR_DISPLAY={'"name": "AstraAsedio Guard"':'"name": "Dragonsreach Ballistae Guard"','"author": "Astra"':'"author": "FacundoSu1986"',
    '"name": "Astra Guard Fire"':'"name": "Dragonsreach Ballistae Guard Fire"','"name": "Astra Guard Operate"':'"name": "Dragonsreach Ballistae Guard Operate"',
    '"name": "Astra Guard TurnLeft"':'"name": "Dragonsreach Ballistae Guard TurnLeft"','"name": "Astra Guard TurnRight"':'"name": "Dragonsreach Ballistae Guard TurnRight"'}
TEST_HALL_GROUPS=(b'CELL',b'NAVI')
DISPLAY_NAMES={'AstraAsedioBallesta':'Siege Ballista','AstraGuardBallista':"Gunner's Ballista",
    'AstraGuardBallistaBaja':"Gunner's Low Ballista",'AstraAsedioProjectile':'Ballista Bolt',
    'AstraGuardProjectile':'Ballista Bolt','AstraAsedioNativeBolt':'Ballista Bolt','AstraGuardAmmo':'Ballista Bolt',
    'AstraAsedioNativeLauncher':'Siege Ballista','AstraAsedioBoltChest':'Steel Bolt Supply',
    'AstraGuardiaNPC':'Whiterun Gunner'}

# 1.0.0 English header: author and description (keyed by the delivered description) as mod managers show them.
HEADER_AUTHOR='FacundoSu1986'
HEADER_EN={'QA v13: tiro bajo y colocaciones modulares':'Dragonsreach Ballistae: siege ballista at the Western Watchtower and Whiterun gunners',
    'QA v20: Atalaya reubicada sin LAND ni NAVM':'Dragonsreach Ballistae: Western Watchtower ballista placement',
    'QA v17: puestos nuevos, retiro de referencias anteriores':'Dragonsreach Ballistae: Whiterun wall tower ballistae',
    'v23 owned guard animation gates and persistent operator sensors':'Dragonsreach Ballistae: guard animation gates and operator sensors'}

def with_esl(plugin,count=None):
    """The delivered TES4 header (or whole plugin) with the light flag, the renamed masters and, when given, a new
    HEDR record count, plus the English author/description. Nothing else of the header changes."""
    assert plugin[:4]==b'TES4' and not struct.unpack_from('<I',plugin,8)[0]&ESL_FLAG,'delivered plugin was already light'
    size=struct.unpack_from('<I',plugin,4)[0];subs=[]
    for k,v in Plugin.subrecords(plugin[24:24+size]):
        name=v.rstrip(b'\0').decode('cp1252','replace')
        if k=='MAST' and name in RENAMED:v=RENAMED[name].encode('cp1252')+b'\0'
        if k=='HEDR' and count is not None:v=v[:4]+struct.pack('<I',count)+v[8:]
        if k=='CNAM':v=HEADER_AUTHOR.encode('cp1252')+b'\0'
        if k=='SNAM':v=HEADER_EN[name].encode('cp1252')+b'\0'
        subs.append(W.sub(k,v))
    body=b''.join(subs);flags=struct.unpack_from('<I',plugin,8)[0]|ESL_FLAG
    return plugin[:4]+struct.pack('<II',len(body),flags)+plugin[12:24]+body+plugin[24+size:]

def verify_main(old,actual):
    """Main plugin: the test hall and NAVI groups go, ten FULL names change, the header follows; every other byte stays."""
    with tempfile.TemporaryDirectory(prefix='astra-main-check-') as directory:
        source=Path(directory)/MAIN;source.write_bytes(old);plugin=Plugin(source)
        changes={}
        for t,o,n,dep in plugin.recorrer():
            if t in ('GRUP','TES4'):continue
            raw=old[o:o+24+n];subs=dict(Plugin.subrecords(raw[24:]));edid=subs.get('EDID',b'').rstrip(b'\0').decode('cp1252')
            if edid in DISPLAY_NAMES:changes[plugin.form_id(o)]=P.modify_subs(raw,{'FULL':W.zstr(DISPLAY_NAMES[edid])})
        assert len(changes)==len(DISPLAY_NAMES),'a renamed record is missing from the delivered plugin'
        body=b'';cursor=plugin.inicio_datos;dropped=0
        while cursor<len(old):
            size=struct.unpack_from('<I',old,cursor+4)[0];group=old[cursor:cursor+size]
            if group[8:12] in TEST_HALL_GROUPS:dropped+=1+sum(1 for t,*_ in plugin.recorrer(cursor+24,cursor+size))
            else:body+=P.transform_groups(group,changes,set(),{})
            cursor+=size
        assert dropped,'the delivered plugin has no test hall'
        hedr=dict(Plugin.subrecords(old[24:plugin.inicio_datos]))['HEDR']
        expected=with_esl(old[:plugin.inicio_datos],struct.unpack_from('<I',hedr,4)[0]-dropped)+body
        assert actual==expected,'Main plugin differs beyond the test-hall removal, the ten in-game names, the renamed masters and the ESL flag'

def repo_name(name):
    """Where a resource of the delivered v27 archive lives now."""
    if name in RENAMED:return RENAMED[name]
    return SEQ_RENAMED.get(name,name)

def _blocks(nif,kind):
    return [(off,size) for t,off,size in nif['bloques'] if t==kind]

def shader_properties(nif):
    """[(shader_type, flags1, flags2, texture_set_ref)] of every BSLightingShaderProperty (SSE stream layout)."""
    data=nif['datos'];found=[]
    for off,_ in _blocks(nif,'BSLightingShaderProperty'):
        kind,=struct.unpack_from('<I',data,off);p=off+4
        p+=4                                              # NiObjectNET.name
        extra,=struct.unpack_from('<I',data,p);p+=4+4*extra
        p+=4                                              # controller
        f1,f2=struct.unpack_from('<II',data,p);p+=8
        p+=16                                             # UV offset + scale
        texture_set,=struct.unpack_from('<i',data,p)
        found.append((kind,f1,f2,texture_set))
    return found

def texture_sets(nif):
    """Lower-cased texture paths of every BSShaderTextureSet, in block order."""
    data=nif['datos'];result=[]
    for off,_ in _blocks(nif,'BSShaderTextureSet'):
        count,=struct.unpack_from('<I',data,off);p=off+4;paths=[]
        for _ in range(count):
            n,=struct.unpack_from('<I',data,p);p+=4
            paths.append(data[p:p+n].decode('cp1252').lower());p+=n
        result.append([x for x in paths if x])
    return result

def shape_names(nif):
    data=nif['datos'];out=[]
    for off,_ in _blocks(nif,'BSTriShape'):
        i,=struct.unpack_from('<i',data,off);out.append(nif['strings'][i])
    return sorted(out)

def bsx_flags(nif):
    data=nif['datos']
    values=[struct.unpack_from('<I',data,off+4)[0] for off,_ in _blocks(nif,'BSXFlags')]
    return values

def verify_voladizo_nif(name,old,actual):
    """v31 redesigned the bastions. What must hold: same scene graph and collision recipe, only the three stockade
    shapes' geometry changes, the vanilla decor shapes are the only additions, and nothing needs a texture that
    is not vanilla."""
    import collections,nif_nodos
    side=VOLADIZO_NIFS[name]
    with tempfile.TemporaryDirectory(prefix='astra-voladizo-nif-') as directory:
        a=Path(directory)/'old.nif';b=Path(directory)/'new.nif';a.write_bytes(old);b.write_bytes(actual)
        before,after=nif_nodos.leer(str(a)),nif_nodos.leer(str(b))
    index=lambda r:{n['nombre']:n for n in r['nodos'].values()}
    was,now=index(before),index(after)
    assert set(now)==set(was),f'{name}: nodes changed {sorted(set(now)^set(was))}'
    assert 'AstraVoladizo_'+side in now,f'{name}: root node missing'
    for node,v in was.items():
        for key in ('tipo','tr','rot','esc'):
            assert now[node][key]==v[key],f'{name}: node {node}.{key} changed'
    count=lambda r:collections.Counter(t for t,_,_ in r['bloques'])
    c0,c1=count(before),count(after)
    for kind in ('bhkCollisionObject','bhkRigidBody','bhkMoppBvTreeShape','bhkCompressedMeshShape','bhkCompressedMeshShapeData'):
        assert c0[kind]==c1[kind]==1,f'{name}: collision block {kind} {c0[kind]} -> {c1[kind]}'
    assert bsx_flags(before)==bsx_flags(after),f'{name}: BSXFlags changed'
    grown={t:c1[t]-c0.get(t,0) for t in c1 if c1[t]!=c0.get(t,0)}
    assert grown=={'BSTriShape':VOLADIZO_DECOR_SHAPES,'BSLightingShaderProperty':VOLADIZO_DECOR_SHAPES,
                   'BSShaderTextureSet':VOLADIZO_DECOR_SHAPES,'NiAlphaProperty':1},f'{name}: block counts differ: {grown}'
    assert not [t for t in c0 if c1[t]<c0[t]],f'{name}: blocks were dropped'
    names0,names1=shape_names(before),shape_names(after)
    assert all(n in names1 for n in names0),f'{name}: stockade shapes lost'
    added=[n for n in names1 if n not in names0]
    assert len(added)==VOLADIZO_DECOR_SHAPES and all(n.startswith('Decor_') for n in added),f'{name}: unexpected shapes {added}'
    # Shaders: static lit meshes only (a skinned flag without a skin instance crashed Community Shaders' PBR
    # path on the guard in 2026-10-12); no skin on any bastion shape.
    assert not _blocks(after,'NiSkinInstance') and not _blocks(after,'BSDismemberSkinInstance')
    for kind,f1,f2,_ in shader_properties(after):
        assert kind==0,f'{name}: shader type {kind} needs actor data'
        assert not f1&SLSF1_SKINNED,f'{name}: skinned shader flag on a static shape'
    allowed={p for paths in texture_sets(before) for p in paths}|VOLADIZO_DECOR_TEXTURES
    used={p for paths in texture_sets(after) for p in paths}
    assert used<=allowed,f'{name}: non-vanilla texture reference {sorted(used-allowed)}'

def verify_resource(name,old,actual):
    if name==CITY:verify_city(old,actual)
    elif name==MAIN:verify_main(old,actual)
    elif name.endswith(POST_NIF):verify_post_nif(old,actual)
    elif name in VOLADIZO_NIFS:verify_voladizo_nif(name,old,actual)
    elif name.startswith(OAR_CONFIG_PREFIX) and name.endswith('config.json'):
        # Git checkout normalizes these five text files. The only edit allowed is the v33 plugin rename.
        expected=old.replace(b'\r\n',b'\n')
        for before,after in RENAMED.items():expected=expected.replace(('"'+before+'"').encode(),('"'+after+'"').encode())
        # v33 rename: the OAR display name/author shown in OAR's in-game menu.
        for before,after in OAR_DISPLAY.items():expected=expected.replace(before.encode(),after.encode())
        assert actual.replace(b'\r\n',b'\n')==expected,name+' content changed beyond the v33 plugin rename'
    elif name in ESL_PLUGINS:assert actual==with_esl(old),name+' differs from delivered v27 scene beyond the v33 ESL flag and masters'
    else:assert actual==old,name+' differs from delivered v27 scene'

def verify_post_nif(old,actual):
    """v31 puts the operator inside the model. Everything that was there must survive unchanged; the only
    additions are the OPERADOR_SOPORTE node and its shapes (and the shader/texture blocks they need)."""
    import collections,nif_nodos
    with tempfile.TemporaryDirectory(prefix='astra-post-nif-') as directory:
        a=Path(directory)/'old.nif';b=Path(directory)/'new.nif';a.write_bytes(old);b.write_bytes(actual)
        before,after=nif_nodos.leer(str(a)),nif_nodos.leer(str(b))
    index=lambda r:{n['nombre']:n for n in r['nodos'].values()}
    was,now=index(before),index(after)
    missing=[n for n in was if n not in now]
    assert not missing,'ballesta_guardia.nif lost nodes: '+', '.join(missing)
    for name,node in was.items():
        for key in ('tipo','tr','rot','esc'):
            assert now[name][key]==node[key],f'ballesta_guardia.nif node {name}.{key} changed'
    expected_nodes={'OPERADOR_SOPORTE','CADENA_I','CADENA_D'}
    assert set(now)-set(was)==expected_nodes,'unexpected new nodes: '+str(sorted(set(now)-set(was)))
    assert now['OPERADOR_SOPORTE']['tipo']=='NiNode'
    count=lambda r:collections.Counter(t for t,_,_ in r['bloques'])
    c0,c1=count(before),count(after)
    grown={t:c1[t]-c0.get(t,0) for t in c1 if c1[t]!=c0.get(t,0)}
    assert grown=={'NiNode':POST_NEW_NODES,'BSTriShape':POST_NEW_SHAPES,'BSLightingShaderProperty':POST_NEW_SHAPES,'BSShaderTextureSet':POST_NEW_SHAPES,'NiAlphaProperty':1},'block counts differ: '+str(grown)
    assert not [t for t in c0 if c1[t]<c0[t]],'blocks were dropped'

def verify_city(old,actual):
    with tempfile.TemporaryDirectory(prefix='astra-edid-check-') as directory:
        source=Path(directory)/CITY;source.write_bytes(old);plugin=Plugin(source)
        records=P.record_map(plugin);changes={}
        for side,start in [('Este',0x04000B40),('Oeste',0x04000B50)]:
            for offset,part in enumerate(['Ballesta','Guardia','Puesto','Espera','Plataforma']):
                fid=start+offset;raw=records[fid]
                assert struct.unpack_from('<I',raw,8)[0]&0xC00==0xC00
                original=f'AstraVoladizo{side}{part}'
                assert dict(Plugin.subrecords(raw[24:]))['EDID']==W.zstr(original)
                changes[fid]=P.modify_subs(raw,{'EDID':W.zstr(f'AstraLegacyVoladizo{side}{part}')})
        # v31: the bastion STATs keep their model and EDID; only the object bounds follow the new mesh.
        for fid,side in VOLADIZO_STATS.items():
            raw=records[fid];subs=dict(Plugin.subrecords(raw[24:]))
            assert raw[:4]==b'STAT'
            assert subs['MODL']==W.zstr('AstraAsedio\\voladizo_'+side+'.nif')
            assert struct.unpack('<6h',subs['OBND'])==VOLADIZO_OBND_OLD,'delivered STAT bounds are not the v15 ones'
            changes[fid]=P.modify_subs(raw,{'OBND':struct.pack('<6h',*VOLADIZO_OBND_NEW)})
        expected=with_esl(old[:plugin.inicio_datos]);cursor=plugin.inicio_datos   # v33: light-plugin flag
        while cursor<len(old):
            size=struct.unpack_from('<I',old,cursor+4)[0]
            assert size>=24 and cursor+size<=len(old)
            expected+=P.transform_groups(old[cursor:cursor+size],changes,set(),{})
            cursor+=size
        assert cursor==len(old)
        assert actual==expected,'City ESP differs beyond the ten approved EDID renames, the two v31 bastion OBNDs, the v33 ESL flag and masters'

def verify_resources():
    folders=[ROOT/'mod',ROOT/'addons/WhiterunTorres',ROOT/'addons/Atalaya',ROOT/'addons/GuardAnim']
    checked=[]
    with zipfile.ZipFile(ROOT/'dist/AstraAsedio_QA_v27_Unificado_MO2.zip') as baseline:
        for name in baseline.namelist():
            if name.startswith('Docs/') or not name.endswith(('.esp','.nif','.hkx','.json','.seq')):continue
            candidates=[folder/repo_name(name) for folder in folders if (folder/repo_name(name)).is_file()]
            assert len(candidates)==1,(name,'ambiguous/missing packaged resource')
            actual=candidates[0].read_bytes();old=baseline.read(name)
            verify_resource(name,old,actual)
            checked.append(name)
    return checked

if __name__=='__main__':print('V30_SCENE_OK',len(verify_resources()),'resources; ten legacy EDIDs, the guard post, the v31 bastions and the v33 ESL/rename/test-hall deltas changed')
