from pathlib import Path
import json, sys, hashlib, time, warnings
import numpy as np
import shapely
from scipy.spatial.distance import cdist
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching
from scipy import ndimage as ndi
from skimage import transform, measure
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from gvd_uav.image_io import load_rgb, segment_rgb, SegmentationParams
from gvd_uav.canopy_regions import find_canopy_regions, region_geometry
from gvd_uav.data_types import GeoRaster, Region, SABDConfig, FilterConfig
from gvd_uav.region_voronoi import generalized_voronoi_of_regions
from gvd_uav.voronoi_wrapper import _flatten, _check_no_crossing, region_voronoi_vertices, CGAL_VERSION
from gvd_uav.uav_localization import separate_touching, extract_candidates

from uuid import uuid4
ROOT=Path(__file__).resolve().parents[4]
OUT=ROOT/"experiments/algorithm_1/testing/phase_03_compact_sets/runs/trials"/("run_"+uuid4().hex[:10])
OUT.mkdir(parents=True,exist_ok=False)
for directory in ("figures","geometry","metrics","logs"):
    (OUT/directory).mkdir()
results={'scope':'read-only production audit; generated diagnostics only','image_gsd_m':0.1,'gsd_status':'assumed, not independently measured','CGAL_VERSION':CGAL_VERSION,'baseline':{},'perturbations':{},'other_images':{},'probes':{},'paper':{}}
def clean(o):
    if isinstance(o,np.ndarray): return o.tolist()
    if isinstance(o,np.generic): return o.item()
    if isinstance(o,Path): return str(o)
    raise TypeError(type(o).__name__)
def save():
    (OUT/'metrics'/'audit.json').write_text(json.dumps(results,default=clean,indent=2,allow_nan=True),encoding='utf8')
def note(s):
    print(s,flush=True)
    with (OUT/'logs'/'execution.log').open('a',encoding='utf8') as f: f.write(s+'\n')
def inside(points,domain,margin=0):
    x0,x1,y0,y1=domain
    return ((points[:,0]>=x0+margin)&(points[:,0]<=x1-margin)&(points[:,1]>=y0+margin)&(points[:,1]<=y1-margin))
def match_counts(a,b,tol):
    if len(a)==0 or len(b)==0: return 0
    mat=csr_matrix(cdist(a,b)<=tol)
    return int((maximum_bipartite_matching(mat,perm_type='column')>=0).sum())
def assess(rgb,params,gsd=.1,origin=(0.,0.),detail=False,cells=False):
    s=segment_rgb(rgb,gsd,params,origin)
    C=find_canopy_regions(s.raster)
    geoms=list(C.geoms.values()); ids=list(C.geoms)
    area=np.array([g.area for g in geoms])
    used=C.labels
    represented=np.isin(used,ids)&(used>0)
    covered=0
    for k,g in C.geoms.items():
        rr,cc=np.nonzero(used==k)
        xy=s.raster.pixel_to_world(rr,cc)
        covered+=int(shapely.contains_xy(g,xy[:,0],xy[:,1]).sum())
    positive_ids=set(map(int,np.unique(s.raster.labels[s.raster.labels>0])))
    omega=shapely.box(C.domain[0],C.domain[2],C.domain[1],C.domain[3])
    pairs=[]; min_gap=np.inf
    if detail:
        for i,a in enumerate(geoms):
            for j in range(i+1,len(geoms)):
                b=geoms[j]; dist=a.distance(b); min_gap=min(min_gap,dist)
                if dist==0: pairs.append({'ids':[ids[i],ids[j]],'intersection_area_m2':a.intersection(b).area})
    pre=s.raster.Phi>.5
    stat={'K':C.K,'labels_before_polygon':len(positive_ids),'discarded_label_ids':sorted(positive_ids-set(ids)),
          'invalid':sum(not g.is_valid for g in geoms),'empty':sum(g.is_empty for g in geoms),'zero_area':sum(g.area<=0 for g in geoms),
          'outside_domain':sum(not omega.buffer(1e-10).covers(g) for g in geoms),
          'raw_threshold_pixels':int(pre.sum()),'clean_canopy_pixels':int(s.canopy.sum()),
          'opening_filter_removed_pixels':int((pre&~s.canopy).sum()),'filled_added_pixels':int((s.canopy&~pre).sum()),
          'labelled_pixels_before_separation':int((s.raster.labels>0).sum()),'pixels_after_separation':int((used>0).sum()),
          'pixels_represented_by_region_ids':int(represented.sum()),'pixel_centres_covered_by_C':covered,
          'coverage_of_clean_mask_percent':100*covered/max(1,int(s.canopy.sum())),
          'sum_polygon_area_m2':float(area.sum()),'polygon_vs_clean_pixel_area_ratio':float(area.sum()/max(gsd**2,s.canopy.sum()*gsd**2)),
          'area_m2':{'min':float(area.min()) if len(area) else None,'median':float(np.median(area)) if len(area) else None,
                     'p90':float(np.percentile(area,90)) if len(area) else None,'max':float(area.max()) if len(area) else None},
          'veg_threshold':float(s.veg_threshold),'region_report':C.report,
          'overlap_pairs':sum(p['intersection_area_m2']>1e-9 for p in pairs) if detail else None,
          'touch_pairs':sum(p['intersection_area_m2']<=1e-9 for p in pairs) if detail else None,
          'actual_min_pair_gap_m':float(min_gap) if detail and np.isfinite(min_gap) else None,
          'G_min_max':[float(s.raster.G.min()),float(s.raster.G.max())], 'Phi_min_max':[float(s.raster.Phi.min()),float(s.raster.Phi.max())]}
    D=None; points=np.zeros((0,2))
    if C.K>=3:
        try:
            D=generalized_voronoi_of_regions(C,compute_cells=cells)
            gvd=D.gvd
            points=gvd.vertices[inside(gvd.vertices,C.domain)]
            stat.update({'GVD_raw':len(gvd),'GVD_inside_domain':len(points),'GVD_inside_6m_core':int(inside(gvd.vertices,C.domain,6).sum()),'GVD_report':D.report})
            if detail:
                residual=[]; violations=[]
                for v,triple in zip(gvd.vertices,gvd.regions):
                    p=shapely.Point(v); ds={k:g.distance(p) for k,g in C.geoms.items()}
                    active=[ds[int(k)] for k in triple]
                    residual.append(max(active)-min(active))
                    violations.append(min(active)-min(ds.values()))
                stat['independent_tie_residual_max_m']=max(residual,default=0.)
                stat['independent_nearest_violation_max_m']=max(violations,default=0.)
                cands,cs=extract_candidates(s.raster,SABDConfig(R=6),FilterConfig(min_descriptor_entropy=.3),regions=C.regions)
                stat['candidate_counts_after_legacy_filters']={'voronoi':sum(c.kind=='voronoi' for c in cands),'interface':sum(c.kind=='interface' for c in cands),'retained_total':len(cands), 'top_L':10, 'stats':{k:v for k,v in cs.items() if isinstance(v,(int,float,str,bool,np.generic))}}
        except Exception as e: stat['GVD_error']=type(e).__name__+': '+str(e)
    else: stat['GVD_skipped']='K<3'
    return s,C,D,points,stat

def plot_case(name,rgb,s,C,D):
    fig,axs=plt.subplots(2,2,figsize=(12,12),constrained_layout=True)
    ext=[C.domain[0],C.domain[1],C.domain[2],C.domain[3]]
    axs[0,0].imshow(rgb,extent=ext); axs[0,0].set_title('RGB, assumed GSD 0.10 m/px')
    axs[0,1].imshow(s.canopy,cmap='gray',extent=ext); axs[0,1].set_title('Clean vegetation mask')
    labels=np.ma.masked_where(C.labels==0,C.labels)
    axs[1,0].imshow(labels,cmap='turbo',interpolation='nearest',extent=ext); axs[1,0].set_title(f'Labels after separation: {C.K} compact sets')
    ax=axs[1,1]; ax.imshow(rgb,extent=ext)
    for k,g in C.geoms.items():
        for p in g.geoms if g.geom_type=='MultiPolygon' else [g]:
            if p.geom_type!='Polygon': continue
            xy=np.asarray(p.exterior.coords); ax.plot(xy[:,0],xy[:,1],color='cyan',lw=.55)
            for h in p.interiors:
                xy=np.asarray(h.coords); ax.plot(xy[:,0],xy[:,1],color='magenta',lw=.7)
        q=g.representative_point(); ax.text(q.x,q.y,str(k),fontsize=6,color='yellow',ha='center')
    if D:
        ax.add_collection(LineCollection(D.gvd.edge_polylines(),colors='yellow',linewidths=.4,alpha=.6))
        v=D.gvd.vertices[inside(D.gvd.vertices,C.domain)]; ax.scatter(v[:,0],v[:,1],s=10,c='red')
    ax.set_title('C boundaries/IDs + GVD (yellow), vertices (red)')
    for ax in axs.flat:
        ax.set_xlim(ext[:2]); ax.set_ylim(ext[2:]); ax.set_xlabel('local x (m)'); ax.set_ylabel('local y (m)')
    fig.suptitle(name); fig.savefig(OUT/'figures'/f'{name}.png',dpi=150); plt.close(fig)

path=Path('examples/rung-ngap-man-can-gio-viviu-14.jpg'); rgb=load_rgb(str(path)); H,W=rgb.shape[:2]
results['source']={'path':str(path),'shape':rgb.shape,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
configs={'hsv_components':SegmentationParams(veg_feature='hsv',region_mode='components'),
         'lab_components':SegmentationParams(veg_feature='lab',region_mode='components'),
         'lab_crowns':SegmentationParams()}
bases={}
for name,params in configs.items():
    t=time.perf_counter(); s,C,D,pts,st=assess(rgb,params,detail=True,cells=name=='hsv_components')
    results['baseline'][name]=st; bases[name]=(s,C,D,pts)
    C.to_geojson(str(OUT/'geometry'/f'{name}_C.geojson'))
    plot_case(name,rgb,s,C,D)
    note('baseline '+name+' '+json.dumps({'K':st['K'],'gvd':st.get('GVD_inside_domain'),'coverage':st['coverage_of_clean_mask_percent'],'elapsed_s':round(time.perf_counter()-t,3)},default=clean))
    save()

rng=np.random.default_rng(42)
variants={'brightness_0.8':(.8*rgb,.1),'brightness_1.2':(np.clip(1.2*rgb,0,1),.1),
          'contrast_0.8':(np.clip(.8*(rgb-.5)+.5,0,1),.1),'noise_sigma_0.01':(np.clip(rgb+rng.normal(0,.01,rgb.shape),0,1),.1),
          'half_resolution':(transform.rescale(rgb,.5,channel_axis=-1,anti_aliasing=True),.2),
          'rotate_90':(np.rot90(rgb),.1),'rotate_5':(transform.rotate(rgb,5,resize=False,mode='edge',preserve_range=True),.1)}
for name,params in configs.items():
    base_s,base_C,base_D,base_pts=bases[name]
    results['perturbations'][name]={}
    refcore=base_pts[inside(base_pts,base_C.domain,6)]
    for variant,(im,gsd) in variants.items():
        s,C,D,pts,st=assess(im,params,gsd=gsd)
        aligned=s.canopy; back=pts.copy()
        if variant=='half_resolution':
            aligned=transform.resize(s.canopy,base_s.canopy.shape,order=0,preserve_range=True,anti_aliasing=False)>.5
        elif variant=='rotate_90':
            aligned=np.rot90(s.canopy,-1)
            back=np.c_[pts[:,1],H*.1-pts[:,0]]
        elif variant=='rotate_5':
            aligned=transform.rotate(s.canopy.astype(float),-5,resize=False,order=0,mode='constant',preserve_range=True)>.5
            cen=np.array([W*.1/2,H*.1/2]); th=np.deg2rad(-5); rot=np.array([[np.cos(th),-np.sin(th)],[np.sin(th),np.cos(th)]])
            back=(pts-cen)@rot.T+cen
        coremask=np.zeros(base_s.canopy.shape,bool); coremask[60:-60,60:-60]=True
        a=base_s.canopy&coremask; b=aligned&coremask
        iou=(a&b).sum()/max(1,(a|b).sum())
        # Restrict both sides to the original 6 m core, and query 6 m core after mapping.
        qcore=back[inside(pts,C.domain,6)&inside(back,base_C.domain,6)]
        if variant=='rotate_5':
            cen=np.array([W*.1/2,H*.1/2]); th=np.deg2rad(5); rot=np.array([[np.cos(th),-np.sin(th)],[np.sin(th),np.cos(th)]])
            ref_in_q=(refcore-cen)@rot.T+cen
            compared_ref=refcore[inside(ref_in_q,C.domain,6)]
        else: compared_ref=refcore
        pairs={str(tol):match_counts(compared_ref,qcore,tol) for tol in [.1,.5]}
        row={'K':st['K'],'GVD_inside_domain':st.get('GVD_inside_domain'), 'GVD_error':st.get('GVD_error'),
             'aligned_mask_IoU_in_6m_core':float(iou),'reference_core_candidates':len(compared_ref),'query_core_candidates':len(qcore),
             'one_to_one_matches_at_tolerance_m':pairs,'recall_0.5m':pairs['0.5']/max(1,len(compared_ref)),
             'precision_0.5m':pairs['0.5']/max(1,len(qcore)),'veg_threshold':st['veg_threshold'],'coverage_percent':st['coverage_of_clean_mask_percent']}
        results['perturbations'][name][variant]=row; note(name+' '+variant+' '+json.dumps(row,default=clean)); save()
    for tag,(x0,y0,w,h) in {'non_square':(100,400,360,240),'river_crop':(500,350,300,300),'query_001':(100,250,300,200),'large_crop':(0,0,600,700)}.items():
        im=rgb[y0:y0+h,x0:x0+w]; origin=(x0*.1,(H-y0-h)*.1)
        s,C,D,pts,st=assess(im,params,origin=origin)
        qdomain=C.domain; ref=base_pts[inside(base_pts,qdomain,6)]; query=pts[inside(pts,qdomain,6)]
        a=base_s.canopy[y0:y0+h,x0:x0+w]; b=s.canopy; cm=np.zeros(a.shape,bool); cm[10:-10,10:-10]=True
        row={'K':st['K'],'GVD_inside_domain':st.get('GVD_inside_domain'),'GVD_error':st.get('GVD_error'),'veg_threshold':st['veg_threshold'],
             'mask_IoU_10px_inset':float((a&b&cm).sum()/max(1,((a|b)&cm).sum())),
             'reference_core_candidates':len(ref),'query_core_candidates':len(query),'matches_0.5m':match_counts(ref,query,.5),
             'coverage_percent':st['coverage_of_clean_mask_percent'],'discarded_label_ids':st['discarded_label_ids']}
        results['perturbations'][name]['crop_'+tag]=row; note(name+' crop_'+tag+' '+json.dumps(row,default=clean)); save()

for name in ['examples/z3.avif','examples/z5.avif']:
    im=load_rgb(name); s,C,D,pts,st=assess(im,configs['hsv_components'],detail=True)
    results['other_images'][name]={'shape':im.shape,**st}; note('other_image '+name+' K='+str(st['K'])); save()

# Exact disk distance checks of the published coordinates; no production reproduction mode added.
disks=np.array([[324,471,60],[583,470,60],[859,441,65],[945.5,694,40],[1037,972,60],[1037,694,40],[1254,902,60],[1386,540,65],[1453,887,55],[1671,815,60]],float)
published=np.array([[991.25,552.958],[736.779,646.462],[569.018,938.94],[991.25,822.47],[1229.449,690.95],[1508.323,702.057],[1346.111,733.212]])
trips=[[3,4,6],[4,2,3],[4,2,5],[5,4,6],[8,7,6],[8,10,9],[8,7,9]]
rows=[]
for xy,tri in zip(published,trips):
    d=np.maximum(0,np.linalg.norm(disks[:,:2]-xy,axis=1)-disks[:,2]); active=d[np.array(tri)-1]
    other=np.delete(d,np.array(tri)-1)
    rows.append({'xy_px':xy,'active_ids':tri,'tie_residual_px':float(np.ptp(active)),'fourth_margin_px':float(other.min()-active.mean())})
results['paper']['published_interior_disk_checks']=rows
bank=np.array([[1250,1261],[1678,1231],[1388,1234],[1287,1376]])
results['paper']['published_bank_disk_checks']=[]
for xy in bank:
    d=np.maximum(0,np.linalg.norm(disks[:,:2]-xy,axis=1)-disks[:,2]); order=np.argsort(d)
    results['paper']['published_bank_disk_checks'].append({'xy_px':xy,'nearest_ids':order[:2]+1,'tie_residual_px':float(d[order[1]]-d[order[0]]),'third_margin_px':float(d[order[2]]-d[order[1]])})
ang=np.linspace(0,2*np.pi,256,endpoint=False); unit=np.c_[np.cos(ang),np.sin(ang)]
regs=[Region(i+1,[d[:2]+d[2]*unit]) for i,d in enumerate(disks)]
gvd=region_voronoi_vertices(regs,bbox=(0,2048,0,1536),parabola_step=2.)
v=gvd.vertices[inside(gvd.vertices,(0,2048,0,1536))]; tv=gvd.regions[inside(gvd.vertices,(0,2048,0,1536))]
results['paper']['independent_256gon_probe']={'vertices_inside_domain':len(v),'max_disk_radial_approximation_error_px':float(65*(1-np.cos(np.pi/256))),
     'published_candidate_nearest_same_triple_error_px':[float(np.linalg.norm(v[np.array([set(t)==set(tri) for t in tv])]-xy,axis=1).min()) if any(set(t)==set(tri) for t in tv) else None for xy,tri in zip(published,trips)]}
np.savez_compressed(OUT/'geometry'/'paper_256gon_probe.npz',vertices=v,triples=tv)
save(); note('paper_probe '+json.dumps(results['paper'],default=clean))

# Confirm defects with tiny controlled fixtures.
sq=np.array([[0.,0.],[1.,0.],[1.,1.],[0.,1.]])
results['probes']['translation_closure']=[{'origin':o,'vertices':len(_flatten([Region(1,[sq+o])])[0][0]),'area':shapely.Polygon(_flatten([Region(1,[sq+o])])[0][0]).area} for o in [(0,0),(500000,100000)]]
results['probes']['short_hole_flags']={'input_rings':2,'flattened_rings':len(_flatten([Region(1,[sq,sq+3],[False])])[0])}
_check_no_crossing([sq*10,sq+2]); results['probes']['containment_overlap_passes_ring_validator']=True
lab=np.zeros((40,80),np.int32); lab[10:30,5:25]=1;lab[19:21,25:65]=1;lab[10:19,25:65]=2;lab[21:30,25:65]=2
r=GeoRaster(np.ones(lab.shape),(lab>0).astype(float),1.,labels=lab); C=find_canopy_regions(r)
original=find_canopy_regions(GeoRaster(np.ones(lab.shape),(lab==1).astype(float),1.,labels=(lab==1).astype(np.int32))).geoms[1]
results['probes']['thin_branch_separation']={'pixels_before':int((lab==1).sum()),'pixels_after':int((C.labels==1).sum()),'hausdorff_px':original.hausdorff_distance(C.geoms[1])}
fig,axs=plt.subplots(1,2,figsize=(12,4),constrained_layout=True)
axs[0].imshow(lab,cmap='tab10',vmin=0,vmax=3);axs[0].set_title('Before separation: label 1 has a 40-px branch')
axs[1].imshow(C.labels,cmap='tab10',vmin=0,vmax=3);axs[1].set_title('After separation: branch disappears, Hausdorff = 40 px')
fig.savefig(OUT/'figures'/'thin_branch_separation.png',dpi=150);plt.close(fig)
# Zero-area repaired Shapely geometry is not the same as raw engine input.
bow=np.array([[0,0],[2,2],[0,2],[2,0]],float); rr=Region(1,[bow]); repaired=region_geometry(rr)
try: _check_no_crossing(_flatten([rr])[0]); e=None
except Exception as exc: e=type(exc).__name__+': '+str(exc)
results['probes']['repair_vs_engine']={'repaired_valid':repaired.is_valid,'repaired_type':repaired.geom_type,'raw_engine_check':e}
empty=Region(1,[]); results['probes']['empty_region_constructor_accepts']=len(empty.rings)==0
nanr=GeoRaster(np.full((2,2),np.nan),np.full((2,2),np.nan),0.)
results['probes']['nan_fields_zero_gsd_accepted']=True
small=np.zeros((12,12),np.int32); small[1,1:4]=1; small[5:9,5:9]=2
sm=find_canopy_regions(GeoRaster(np.ones(small.shape),(small>0).astype(float),1.,labels=small))
results['probes']['discarded_labels_remain_in_C_labels']={'region_ids':sm.ids(),'positive_label_ids':np.unique(sm.labels[sm.labels>0])}
save();note('DONE '+str(OUT))
