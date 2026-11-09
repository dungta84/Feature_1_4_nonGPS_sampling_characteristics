"""Evaluation-only crop offsets. Call after the prediction has been saved."""
import numpy as np
from core.localization import image_size


def evaluate_crop(prediction, ground_truth, query_size_wh, reference_size_wh):
    if ground_truth is None:
        return dict(status='not_provided')
    query_size, reference_size = image_size(query_size_wh), image_size(reference_size_wh)
    rect = np.asarray([ground_truth[k] for k in ('x0', 'y0', 'width', 'height')])
    if (rect.shape != (4,) or rect.dtype.kind not in 'iu' or (rect[:2] < 0).any()
            or not np.array_equal(rect[2:], query_size)
            or (rect[:2]+query_size > reference_size).any()):
        raise ValueError('Ground-truth crop rectangle does not fit the images')
    left, top, width, height = rect
    center_upper = np.array([left+width/2, top+height/2])
    if any(k in ground_truth and ground_truth[k] != center_upper[i]
           for i, k in enumerate(('center_x', 'center_y'))):
        raise ValueError('Ground-truth centre disagrees with crop rectangle')
    center_lower = np.array([center_upper[0], reference_size[1]-center_upper[1]])
    result = dict(status='evaluated' if prediction else 'no_prediction',
                  units='pixels', ground_truth_center_px_upper_left=center_upper.tolist(),
                  ground_truth_center_px_lower_left=center_lower.tolist(),
                  crop_reference_upper_left_xywh=rect.tolist(),
                  same_source_crop=True, flight_accuracy_established=False)
    if prediction:
        true_candidate = (np.asarray(prediction['candidate']['query_px_lower_left'])
                          + [left, reference_size[1]-top-height])
        result.update(
            ground_truth_candidate_px_lower_left=true_candidate.tolist(),
            candidate_error_px=float(np.linalg.norm(
                np.asarray(prediction['candidate']['reference_px_lower_left'])-true_candidate)),
            image_center_error_px=float(np.linalg.norm(
                np.asarray(prediction['image_center_extension']['reference_px_lower_left'])-center_lower)))
    return result
