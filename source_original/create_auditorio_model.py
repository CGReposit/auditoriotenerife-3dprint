import os, math, json, textwrap, time
import numpy as np
from skimage import measure
import trimesh
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

# -------------------------------
# Utility SDF functions
# -------------------------------

def sd_box(X,Y,Z, cx,cy,cz, bx,by,bz):
    qx = np.abs(X-cx) - bx
    qy = np.abs(Y-cy) - by
    qz = np.abs(Z-cz) - bz
    ox = np.maximum(qx, 0.0)
    oy = np.maximum(qy, 0.0)
    oz = np.maximum(qz, 0.0)
    outside = np.sqrt(ox*ox + oy*oy + oz*oz)
    inside = np.minimum(np.maximum(np.maximum(qx, qy), qz), 0.0)
    return outside + inside

def sd_round_box(X,Y,Z, cx,cy,cz, bx,by,bz, r):
    return sd_box(X,Y,Z, cx,cy,cz, max(bx-r,0), max(by-r,0), max(bz-r,0)) - r

def sd_ellipsoid(X,Y,Z, cx,cy,cz, rx,ry,rz):
    # Approximate signed distance to ellipsoid (Inigo Quilez formulation)
    px=(X-cx); py=(Y-cy); pz=(Z-cz)
    k0=np.sqrt((px/rx)**2 + (py/ry)**2 + (pz/rz)**2)
    k1=np.sqrt((px/(rx*rx))**2 + (py/(ry*ry))**2 + (pz/(rz*rz))**2)
    return k0*(k0-1.0)/(k1 + 1e-8)

def smooth_min(a,b,k):
    # Polynomial smooth union; k in mm
    h = np.maximum(k - np.abs(a-b), 0.0) / k
    return np.minimum(a,b) - h*h*h*k*(1.0/6.0)

def combine_extruded(d2, dy):
    # SDF of intersection of 2D feature with y-slab, with rounded outside edges
    ox=np.maximum(d2,0.0); oy=np.maximum(dy,0.0)
    return np.sqrt(ox*ox+oy*oy) + np.minimum(np.maximum(d2,dy),0.0)

def roof_curve_sdf(X,Y,Z, xmin=-28.0, xmax=28.0):
    t = np.clip((X - xmin)/(xmax-xmin), 0.0, 1.0)
    # cubic-like flowing roof: low at both ends, high at the middle, slightly asymmetric
    zc = 7.75 + 22.0*(np.maximum(np.sin(np.pi*t),0.0)**0.86) + 0.95*t
    # use x itself as monotonic curve parameter; endpoint behavior handled by clamping t
    xc = xmin + (xmax-xmin)*t
    # a subtle lateral sweep so the plan view is not a simple extrusion
    yc = 4.8 + 1.2*np.cos(np.pi*(t-0.12))
    radius = 0.78 + 0.25*np.sin(np.pi*t)  # total printable thickness ~1.56-2.06 mm
    half_width = 6.35 + 0.9*np.sin(np.pi*t) # broad sheet across the building
    d2 = np.sqrt((X-xc)**2 + (Z-zc)**2) - radius
    dy = np.abs(Y-yc) - half_width
    return combine_extruded(d2, dy)

def arch_curve_sdf(X,Y,Z, xhalf, zbase, zheight, ycenter, half_width, radius, power=0.9):
    t = np.clip((X + xhalf)/(2*xhalf), 0.0, 1.0)
    xc = -xhalf + 2*xhalf*t
    zc = zbase + zheight*(np.maximum(np.sin(np.pi*t),0.0)**power)
    d2 = np.sqrt((X-xc)**2 + (Z-zc)**2) - radius
    dy = np.abs(Y-ycenter)-half_width
    return combine_extruded(d2, dy)

def oriented_box_yrot_sdf(X,Y,Z, cx,cy,cz, bx,by,bz, angle_deg, r=0.0):
    a = math.radians(angle_deg)
    ca = math.cos(a); sa=math.sin(a)
    px = X-cx; py=Y-cy; pz=Z-cz
    # inverse rotate about Y
    lx = ca*px - sa*pz
    lz = sa*px + ca*pz
    if r > 0:
        return sd_round_box(lx,py,lz,0,0,0,bx,by,bz,r)
    else:
        return sd_box(lx,py,lz,0,0,0,bx,by,bz)

def make_text_mask(text='TENERIFE', letter_height_mm=4.25, width_mm=25.2, px_per_mm=90):
    # Use a sturdy geometric-ish sans font; fall back to default if needed.
    font_paths = [
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        '/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'
    ]
    fp = next((p for p in font_paths if os.path.exists(p)), None)
    # find font size that yields desired letter height
    target_px = int(letter_height_mm*px_per_mm)
    size=target_px
    if fp:
        # tune height
        for trial in range(max(10, target_px-60), target_px+100):
            f=ImageFont.truetype(fp, trial)
            bbox = f.getbbox(text)
            h=bbox[3]-bbox[1]
            if h>=target_px:
                size=trial; break
        font=ImageFont.truetype(fp, size)
    else:
        font=ImageFont.load_default()
    # manually add tracking by drawing characters
    char_bboxes=[font.getbbox(ch) for ch in text]
    char_widths=[bb[2]-bb[0] for bb in char_bboxes]
    raw_w=sum(char_widths)
    tracking_px = int(0.55*px_per_mm)  # will be rescaled to target width
    draw_w = raw_w + tracking_px*(len(text)-1) + 20
    draw_h = target_px + 60
    img=Image.new('L',(draw_w,draw_h),0)
    draw=ImageDraw.Draw(img)
    x=10
    # align by bbox top
    b_all=font.getbbox(text)
    y=30 - b_all[1]
    for ch,w,bb in zip(text,char_widths,char_bboxes):
        draw.text((x-bb[0], y), ch, font=font, fill=255)
        x += w + tracking_px
    # crop to content
    arr=np.array(img)>0
    arr=ndimage.binary_fill_holes(arr)
    ys,xs=np.nonzero(arr)
    arr=arr[max(ys.min()-3,0):ys.max()+4, max(xs.min()-3,0):xs.max()+4]
    # thicken a little to keep counters/strokes robust at miniature size
    arr=ndimage.binary_dilation(arr, iterations=1)
    # rescale target dims using PIL nearest
    target_w = int(width_mm*px_per_mm)
    target_h = int(letter_height_mm*px_per_mm)
    img2=Image.fromarray((arr*255).astype('uint8')).resize((target_w,target_h), Image.Resampling.NEAREST)
    mask=np.array(img2)>0
    return mask, width_mm, letter_height_mm

TEXT_MASK, TEXT_W, TEXT_H = make_text_mask()

def eval_text_inside(X,Y,Z):
    # Front embossed text on the base, centered vertically, placed on the right-front face.
    x0 = 5.2
    z0 = 0.55
    front_y = -24.05
    relief = 0.82
    # mild overlap into base to guarantee a true union in marching cubes
    y_inside = (Y >= front_y - relief) & (Y <= front_y + 0.18)
    xnorm = (X - x0) / TEXT_W
    znorm = (Z - z0) / TEXT_H
    ix = np.floor(xnorm * (TEXT_MASK.shape[1]-1)).astype(np.int32)
    iz = np.floor((1.0-znorm) * (TEXT_MASK.shape[0]-1)).astype(np.int32)
    valid = y_inside & (ix>=0) & (ix<TEXT_MASK.shape[1]) & (iz>=0) & (iz<TEXT_MASK.shape[0])
    inside = np.zeros_like(valid, dtype=bool)
    if np.any(valid):
        ix_b = np.broadcast_to(ix, valid.shape)
        iz_b = np.broadcast_to(iz, valid.shape)
        inside[valid] = TEXT_MASK[iz_b[valid], ix_b[valid]]
    return inside

# -------------------------------
# Main SDF scene
# -------------------------------

def scene_sdf(X,Y,Z, include_text=True):
    # integrated display base: 64.8 x 48.1 x 4.8 mm, with rounded/chamfer-like edges
    d = sd_round_box(X,Y,Z, 0.0,0.0,2.40, 32.40,24.05,2.40, 0.48)
    base_top = 4.80

    # Low architectural plinth and side masses (all overlap base for watertight union)
    d = smooth_min(d, sd_round_box(X,Y,Z, 0, 1.8,5.45, 23.5,15.0,0.95, 0.25), 0.35)
    d = smooth_min(d, sd_round_box(X,Y,Z, -22.5, 0.8,6.05, 4.0,13.8,1.1, 0.25), 0.30)
    d = smooth_min(d, sd_round_box(X,Y,Z, 22.8, 0.5,6.15, 3.9,13.2,1.1, 0.25), 0.30)

    # Major auditorium body as a smooth, solid volume
    body = sd_ellipsoid(X,Y,Z, 0.0, 1.5, 9.45, 19.5, 12.8, 7.4)
    # flatten/merge its base cleanly into the plinth by adding a low oval plinth volume
    d = smooth_min(d, body, 0.65)
    d = smooth_min(d, sd_round_box(X,Y,Z, 0, -4.5,7.05, 17.7,7.7,2.0, 0.35), 0.45)

    # Lower arched auditorium roof/shell and front arch
    d = smooth_min(d, arch_curve_sdf(X,Y,Z, 18.4, 5.50, 8.50, -11.4, 6.15, 0.88, 0.86), 0.35)
    d = smooth_min(d, arch_curve_sdf(X,Y,Z, 17.2, 5.15, 7.65, -16.25, 0.88, 0.90, 0.88), 0.25)

    # recessed glazing panel behind the arch (solid panel with raised ribs)
    d = smooth_min(d, sd_round_box(X,Y,Z, 0, -16.55,8.45, 13.0,0.40,2.95,0.10), 0.16)
    # Vertical ribs, deliberately robust (>0.75 mm visible width, attached to panel)
    rib_positions=np.linspace(-11.8,11.8,10)
    for i,xr in enumerate(rib_positions):
        top=10.35 - 0.9*(xr/12.5)**2
        h=max(1.65, (top-5.55)/2.0)
        zc=5.55+h
        d=smooth_min(d, sd_round_box(X,Y,Z, xr,-17.02,zc, 0.38,0.34,h,0.08), 0.08)
    d=smooth_min(d, sd_round_box(X,Y,Z,0,-17.02,5.48, 12.6,0.35,0.28,0.08),0.08)

    # Stylized stepped plaza: broad shallow terraces rather than fragile stair risers
    for i in range(7):
        yc = -18.8 + i*1.34
        bx = 23.8 - i*1.55
        bz = 0.24
        zc = base_top + 0.13 + i*0.015
        d = smooth_min(d, sd_round_box(X,Y,Z, 0, yc, zc, bx, 0.29, bz, 0.06), 0.06)
    # side terrace geometry, simplified into durable strips
    for side in [-1,1]:
        for i in range(4):
            d=smooth_min(d, sd_round_box(X,Y,Z, side*(22.0-i*1.2), -12.0+i*1.55, 5.04, 5.2,0.25,0.22,0.05),0.05)

    # Sloping inner shell/sail elements, thick enough to print
    d = smooth_min(d, oriented_box_yrot_sdf(X,Y,Z, -2.5,-0.3,14.0, 17.5,5.2,0.85, -18.0, r=0.20), 0.30)
    d = smooth_min(d, oriented_box_yrot_sdf(X,Y,Z, 9.5,3.3,16.5, 12.0,4.4,0.80, 22.0, r=0.18), 0.26)

    # Main iconic Calatrava sweeping roof: one robust, flowing sheet/blade
    d = smooth_min(d, roof_curve_sdf(X,Y,Z), 0.38)

    # Structural root blocks/fillets under the roof (prevents visual/physical float)
    d = smooth_min(d, sd_round_box(X,Y,Z, -25.0,5.0,7.2, 3.8,6.0,2.3,0.35), 0.45)
    d = smooth_min(d, sd_round_box(X,Y,Z, 25.0,3.2,7.4, 4.1,6.2,2.4,0.35), 0.45)
    d = smooth_min(d, sd_round_box(X,Y,Z, 0.0,6.6,7.2, 13.6,4.6,1.5,0.25), 0.35)

    if include_text:
        inside = eval_text_inside(X,Y,Z)
        # Make text a solid protrusion; inside values set negative enough to union cleanly
        d = np.where(inside, np.minimum(d, -0.25), d)
    return d.astype(np.float32)

def build_mesh(pitch=0.16, out_stl='/mnt/data/auditorio_tenerife_65mm_print_ready.stl'):
    # Bounds include enough exterior margin for a sealed marching-cubes surface.
    x_min,x_max = -32.9, 32.9
    y_min,y_max = -25.25, 24.85
    z_min,z_max = -0.75, 32.55
    xs = np.arange(x_min, x_max + pitch*0.5, pitch, dtype=np.float32)
    ys = np.arange(y_min, y_max + pitch*0.5, pitch, dtype=np.float32)
    zs = np.arange(z_min, z_max + pitch*0.5, pitch, dtype=np.float32)
    nx,ny,nz=len(xs),len(ys),len(zs)
    print('grid', nx,ny,nz, 'voxels', nx*ny*nz, 'pitch', pitch, flush=True)
    vol=np.empty((nz,ny,nx), dtype=np.float32)
    X2,Y2=np.meshgrid(xs,ys,indexing='xy')
    X2=X2.astype(np.float32); Y2=Y2.astype(np.float32)
    chunk=12
    t0=time.time()
    for k in range(0,nz,chunk):
        zchunk=zs[k:k+chunk]
        Z=zchunk[:,None,None]
        # broadcast X/Y to z chunk
        d=scene_sdf(X2[None,:,:],Y2[None,:,:],Z, include_text=True)
        vol[k:k+len(zchunk)] = d
        if k%60==0:
            print(' z',k,'/',nz,'time',round(time.time()-t0,1), flush=True)
    # Ensure outside boundaries are positive. The bottom is included by SDF, not clipped.
    verts, faces, normals, values = measure.marching_cubes(vol, level=0.0, spacing=(pitch,pitch,pitch), allow_degenerate=False)
    # skimage verts are in z,y,x order; convert to x,y,z and add origin
    vertices=np.column_stack((verts[:,2]+x_min, verts[:,1]+y_min, verts[:,0]+z_min)).astype(np.float32)
    mesh=trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    # Smooth normals/geometry lightly, preserving lower datum and overall silhouette
    # Taubin smoothing keeps volume more stable than Laplacian; limited iterations to keep text crisp.
    if os.environ.get('SMOOTH','1') != '0':
        try:
            trimesh.smoothing.filter_taubin(mesh, lamb=0.35, nu=-0.37, iterations=2)
        except Exception as e:
            print('smoothing skipped', e)
    # Set the display underside to a clean z=0 datum where appropriate.
    mesh.vertices[mesh.vertices[:,2] < 0.04, 2] = 0.0
    # Trim tiny numerical excursions to design envelope without rescaling the model.
    # Do not alter normal dimensions except strict safety against floating-point overshoot.
    mesh.vertices[:,0] = np.clip(mesh.vertices[:,0], -32.5, 32.5)
    mesh.vertices[:,1] = np.clip(mesh.vertices[:,1], -24.9, 24.1)
    mesh.vertices[:,2] = np.clip(mesh.vertices[:,2], 0.0, 32.2)
    if os.environ.get('FAST','0') != '1':
        try:
            mesh.update_faces(mesh.unique_faces())
            mesh.update_faces(mesh.nondegenerate_faces())
            mesh.remove_unreferenced_vertices()
        except Exception as e:
            print('cleanup skipped', e)
        trimesh.repair.fix_normals(mesh)
    mesh.export(out_stl)
    return mesh

def write_faceted_step(mesh, path, name='Auditorio de Tenerife 65mm souvenir'):
    # A compact STEP faceted BREP for CAD interchange/editing.
    # Units are millimetres. Vertices are reused; each triangle becomes a FACE with a POLY_LOOP.
    verts=np.asarray(mesh.vertices, dtype=float)
    faces=np.asarray(mesh.faces, dtype=np.int64)
    # Build lines incrementally
    eid=1
    lines=[]
    def add(s):
        nonlocal eid
        lines.append(f"#{eid}={s};")
        eid += 1
        return eid-1
    # contexts
    app=add("APPLICATION_CONTEXT('mechanical design')")
    apd=add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{app})")
    pc=add(f"PRODUCT_CONTEXT('',#{app},'mechanical')")
    prod=add(f"PRODUCT('{name}','{name}','', (#{pc}))")
    pdf=add(f"PRODUCT_DEFINITION_FORMATION('','',#{prod})")
    pdc=add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app},'design')")
    pd=add(f"PRODUCT_DEFINITION('design','',#{pdf},#{pdc})")
    pds=add(f"PRODUCT_DEFINITION_SHAPE('','',#{pd})")
    origin=add("CARTESIAN_POINT('',(0.,0.,0.))")
    zdir=add("DIRECTION('',(0.,0.,1.))")
    xdir=add("DIRECTION('',(1.,0.,0.))")
    axis=add(f"AXIS2_PLACEMENT_3D('',#{origin},#{zdir},#{xdir})")
    length=add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
    angle=add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
    solidang=add("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    guac=add(f"GLOBAL_UNIT_ASSIGNED_CONTEXT((#{length},#{angle},#{solidang}))")
    unc=add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(0.001),#{length},'distance_accuracy_value','model tolerance')")
    grc=add(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#{unc}))GLOBAL_UNIT_ASSIGNED_CONTEXT((#{length},#{angle},#{solidang}))REPRESENTATION_CONTEXT('','3D'))")
    # cartesian points
    point_ids=[]
    for v in verts:
        point_ids.append(add(f"CARTESIAN_POINT('',({v[0]:.6f},{v[1]:.6f},{v[2]:.6f}))"))
    face_ids=[]
    for f in faces:
        pl=add(f"POLY_LOOP('',(#{point_ids[f[0]]},#{point_ids[f[1]]},#{point_ids[f[2]]}))")
        fb=add(f"FACE_OUTER_BOUND('',#{pl},.T.)")
        face=add(f"FACE('',(#{fb}))")
        face_ids.append(face)
    # split long entity lists for readability? STEP list can be long but valid.
    shell=add("CLOSED_SHELL('',(" + ','.join(f"#{i}" for i in face_ids) + "))")
    brep=add(f"FACETED_BREP('{name}',#{shell})")
    rep=add(f"SHAPE_REPRESENTATION('{name}',(#{axis},#{brep}),#{grc})")
    sdr=add(f"SHAPE_DEFINITION_REPRESENTATION(#{pds},#{rep})")
    header = "ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('Faceted BREP generated from production mesh'),'2;1');\nFILE_NAME('auditorio_tenerife_65mm_editable.step','2026-07-05T00:00:00',('OpenAI'),('OpenAI'),'ChatGPT','ChatGPT','');\nFILE_SCHEMA(('AUTOMOTIVE_DESIGN'));\nENDSEC;\nDATA;\n"
    footer = "\nENDSEC;\nEND-ISO-10303-21;\n"
    with open(path,'w') as f:
        f.write(header)
        f.write('\n'.join(lines))
        f.write(footer)

def quality_report(mesh, path):
    comps=mesh.split(only_watertight=False)
    report={
        'vertices': int(len(mesh.vertices)),
        'faces': int(len(mesh.faces)),
        'bounds_mm': mesh.bounds.tolist(),
        'extents_mm': mesh.extents.tolist(),
        'is_watertight': bool(mesh.is_watertight),
        'is_winding_consistent': bool(mesh.is_winding_consistent),
        'euler_number': int(mesh.euler_number),
        'components': int(len(comps)),
        'volume_mm3': float(mesh.volume),
        'area_mm2': float(mesh.area)
    }
    with open(path,'w') as f:
        json.dump(report,f,indent=2)
    return report

if __name__=='__main__':
    stl='/mnt/data/auditorio_tenerife_65mm_print_ready.stl'
    mesh=build_mesh(pitch=float(os.environ.get('PITCH','0.16')), out_stl=stl)
    report=quality_report(mesh, '/mnt/data/auditorio_tenerife_65mm_quality_report.json')
    print(json.dumps(report,indent=2))
    # Generate a lower resolution faceted STEP for manageable CAD import/editing.
    step_mesh=build_mesh(pitch=float(os.environ.get('STEP_PITCH','0.26')), out_stl='/mnt/data/auditorio_tenerife_65mm_step_source.stl')
    write_faceted_step(step_mesh, '/mnt/data/auditorio_tenerife_65mm_editable.step')
    quality_report(step_mesh, '/mnt/data/auditorio_tenerife_65mm_step_source_report.json')
