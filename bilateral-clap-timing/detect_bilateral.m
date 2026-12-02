function detect_bilateral(outputDirectory)
% Count-unconstrained magnitude peak detection; no missing-clap imputation.
root=char(outputDirectory);
manifest=jsondecode(fileread(fullfile(root,'manifest.json')));
out=struct([]);
for k=1:numel(manifest)
    m=manifest(k); a=readmatrix(m.source,'FileType','text');
    t=a(:,2); y=sqrt(sum(a(:,3:5).^2,2));
    assert(all(isfinite(t))&&all(isfinite(y)));
    nonpositive=nnz(diff(t)<=0);
    % Duplicate times: retain largest magnitude at that time, log count.
    [t,~,ix]=unique(t); y=accumarray(ix,y,[],@max);
    base=y(1:min(300,numel(y))); baseline=mean(base);
    noise=1.4826*median(abs(base-median(base))); distance=500;
    bootstrap=findpeaks(y,t,'MinPeakHeight',3*baseline,'MinPeakDistance',distance);
    fallback=isempty(bootstrap);
    if fallback, scale=prctile(y,99.5); else, scale=median(bootstrap); end
    target=max(baseline+6*noise,baseline+0.2*(scale-baseline));
    threshold=baseline/2+50*ceil((target-baseline/2)/50);
    [heights,peaks]=findpeaks(y,t,'MinPeakHeight',threshold,'MinPeakDistance',distance);
    one=m;one.times_ms=peaks(:);one.heights=heights(:);one.threshold=threshold;
    one.baseline=baseline;one.baseline_noise=noise;one.bootstrap_fallback=fallback;
    one.nonpositive_original=nonpositive;one.duplicate_samples_removed=size(a,1)-numel(t);
    one.start_ms=t(1);one.end_ms=t(end);one.min_peak_distance_ms=distance;
    one.large_gaps=nnz(diff(t)>20);one.n_detected=numel(peaks);
    if isempty(out),out=one;else,out(k)=one;end
    if mod(k,50)==0,fprintf('DETECTED %d / %d\n',k,numel(manifest));end
end
fid=fopen(fullfile(root,'detections.json'),'w','n','UTF-8');
fprintf(fid,'%s',jsonencode(out));fclose(fid);
fprintf('DETECTION_COMPLETE\n');
end
