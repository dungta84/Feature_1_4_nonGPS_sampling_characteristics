"""Static scientific figures, drawn in metres with equal coordinate scales."""
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as Patch

ORIGINAL = '#222222'
OUTPUT = '#2769aa'
ADDED = '#40a463'
LOST = '#ed8b35'


def paint(ax, geom, color, alpha=.25):
    if geom is None or geom.is_empty:
        return
    if geom.geom_type == 'Polygon':
        ax.add_patch(Patch(np.asarray(geom.exterior.coords),facecolor=color,edgecolor='none',alpha=alpha))
        for interior in geom.interiors:
            ax.add_patch(Patch(np.asarray(interior.coords),facecolor='white',edgecolor='none'))
    else:
        for part in getattr(geom,'geoms',[]):
            paint(ax,part,color,alpha)


def boundary(ax, geom, color, *, lw=1.2, label=None):
    if geom is not None:
        p=np.asarray(geom.exterior.coords)
        ax.plot(p[:,0],p[:,1],color=color,lw=lw,label=label)


def setup(ax, bounds):
    x0,y0,x1,y1=bounds
    pad=max(x1-x0,y1-y0,.1)*.10
    ax.set(xlim=(x0-pad,x1+pad),ylim=(y0-pad,y1+pad),xlabel='x (m)',ylabel='y (m)')
    ax.set_aspect('equal'); ax.grid(alpha=.15)


def region_figure(original, output, result, path, *, dpi=110):
    fig,axes=plt.subplots(1,3,figsize=(12,4),layout='constrained')
    bounds=original.bounds if output is None else original.union(output).bounds
    for ax in axes: setup(ax,bounds)
    paint(axes[0],original,ORIGINAL,.10);boundary(axes[0],original,ORIGINAL)
    axes[0].set_title(f"Original: {result['n_vertices_before']} vertices\n{original.area:.3f} m²")
    if output is not None:
        paint(axes[1],output,OUTPUT,.15);boundary(axes[1],output,OUTPUT)
        axes[1].set_title(f"Processed: {result['n_vertices_after']} vertices\n{output.area:.3f} m²")
        paint(axes[2],output.difference(original),ADDED,.55)
        paint(axes[2],original.difference(output),LOST,.65)
        boundary(axes[2],original,ORIGINAL,label='Original')
        boundary(axes[2],output,OUTPUT,label='Processed')
        axes[2].set_title(f"IoU {result['iou']:.3f}; area {result['area_change_pct']:+.2f}%")
        axes[2].legend(fontsize=7)
    else:
        raw=np.asarray(result.get('vertices',[]),dtype=float)
        if raw.size:
            axes[1].plot(raw[:,0],raw[:,1],'o--',color=OUTPUT,ms=3)
        axes[1].set_title('Invalid/unsupported output')
        axes[2].text(.02,.5,str(result.get('reason',''))[:150],transform=axes[2].transAxes,wrap=True,fontsize=8)
    epsilon=result.get('epsilon_m')
    extra='' if epsilon is None else f'; epsilon={epsilon:.4g} m'
    fig.suptitle(f"{result['method']} — region {result['region_id']}{extra}\nGreen: added area; orange: lost area; raw result")
    fig.savefig(path,dpi=dpi);plt.close(fig)


def overview(originals, outputs, path, *, method, variant, rgb=None, gsd=.1, dpi=110):
    fig,axes=plt.subplots(1,2,figsize=(12,8),layout='constrained')
    all_geoms=list(originals.values())+list(outputs.values())
    if rgb is not None:
        h,w=rgb.shape[:2]; bounds=(0,0,w*gsd,h*gsd)
        for ax in axes: ax.imshow(rgb,extent=(0,w*gsd,0,h*gsd),origin='upper')
    elif all_geoms:
        b=np.array([g.bounds for g in all_geoms]);bounds=(b[:,0].min(),b[:,1].min(),b[:,2].max(),b[:,3].max())
    else:
        bounds=(0,0,1,1)
    for ax,geoms,title in zip(axes,(originals,outputs),('Original polygons','Raw processed polygons')):
        setup(ax,bounds);ax.set_title(f'{title}: {len(geoms)}')
        for ident,g in geoms.items():
            boundary(ax,g,OUTPUT if ax is axes[1] else ORIGINAL,lw=.7)
            p=g.representative_point()
            ax.text(p.x,p.y,str(ident),fontsize=5,color='black',ha='center',va='center',
                    bbox=dict(facecolor='white',edgecolor='none',alpha=.7,pad=.3))
    fig.suptitle(f'{method}: {variant}; assumed GSD {gsd:g} m/pixel')
    fig.savefig(path,dpi=dpi);plt.close(fig)


def metric_figure(rows, path, *, title, dpi=110):
    fig,axes=plt.subplots(1,3,figsize=(12,4),layout='constrained')
    good=[r for r in rows if r.get('output_valid')]
    ids=[r['region_id'] for r in good]
    for field,ax,label in zip(('area_change_pct','iou','hausdorff_boundary_approx_m'),axes,
                             ('Area change (%)','IoU','Sampled boundary Hausdorff (m)')):
        ax.plot(ids,[r[field] for r in good],'.',ms=4);ax.set(xlabel='Region ID',ylabel=label);ax.grid(alpha=.2)
    fig.suptitle(title);fig.savefig(path,dpi=dpi);plt.close(fig)
