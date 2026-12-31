// Exact 16-column augmenting paths. The scalar solver handles other sizes,
// CPUs without AVX2, and unusually large costs. Never use approximate bids.
#if defined(__x86_64__) && defined(__GNUC__)
__attribute__((target("avx2")))
static bool solve16_40(const Cost &a,int rows,int *ans){
    using I=__m256i;
    const I zero=_mm256_setzero_si256(), inf=_mm256_set1_epi32(1<<29);
    I lo[2]={inf,inf},bound=zero;
    for(int i=0;i<rows;i++)for(int h=0;h<2;h++){
        I x=_mm256_loadu_si256((const I*)(a.v[i]+8*h));
        lo[h]=_mm256_min_epi32(lo[h],x);
        bound=_mm256_max_epu32(bound,_mm256_abs_epi32(x));
    }
    // Absolute values below 2^21 and at most 16 augmentations keep
    // path costs below the sentinel. Unsigned comparison catches INT_MIN.
    if(!_mm256_testz_si256(bound,_mm256_set1_epi32(~((1<<21)-1))))return false;
    if(rows!=16)lo[0]=lo[1]=zero;
    int owner[17]={},u[17]={},entered[17]={},stack[17];
    alignas(32) int v[16]={},prev[16];
    unsigned available=65535;
    const I index=_mm256_setr_epi32(1,2,4,8,16,32,64,128);
    for(int i=1;i<=rows;i++){
        int at=16,distance=0,len=0;owner[16]=i;
        I slack[2]={inf,inf},pred[2]={zero,zero},price[2];
        for(int h=0;h<2;h++)price[h]=_mm256_add_epi32(lo[h],_mm256_load_si256((const I*)(v+8*h)));
        unsigned open=65535;
        while(owner[at]){
            stack[len++]=at;entered[at]=distance;int row=owner[at];
            I delta=_mm256_set1_epi32(distance-u[row]),from=_mm256_set1_epi32(at),key[2];
            for(int h=0;h<2;h++){
                I c=_mm256_loadu_si256((const I*)(a.v[row-1]+h*8));
                I x=_mm256_sub_epi32(_mm256_add_epi32(c,delta),price[h]);
                I better=_mm256_cmpgt_epi32(slack[h],x);
                pred[h]=_mm256_blendv_epi8(pred[h],from,better);
                slack[h]=_mm256_min_epi32(slack[h],x);
                I closed=_mm256_cmpeq_epi32(zero,_mm256_and_si256(index,_mm256_set1_epi32(open>>(8*h))));
                key[h]=_mm256_blendv_epi8(slack[h],inf,closed);
            }
            I best=_mm256_min_epi32(key[0],key[1]);
            best=_mm256_min_epi32(best,_mm256_permute2x128_si256(best,best,1));
            best=_mm256_min_epi32(best,_mm256_shuffle_epi32(best,0x4e));
            best=_mm256_min_epi32(best,_mm256_shuffle_epi32(best,0xb1));
            distance=_mm256_extract_epi32(best,0);
            unsigned ties=unsigned(_mm256_movemask_ps(_mm256_castsi256_ps(_mm256_cmpeq_epi32(best,key[0]))))|
               (unsigned(_mm256_movemask_ps(_mm256_castsi256_ps(_mm256_cmpeq_epi32(best,key[1]))))<<8);
            at=__builtin_ctz(ties&available?ties&available:ties);
            open^=1u<<at;
            // Finalize the predecessor as soon as this column leaves the
            // open set. Subsequent vector lanes for it are ignored.
            alignas(32) int indices[8];
            _mm256_store_si256((I*)indices,pred[at>>3]);prev[at]=indices[at&7];
        }
        available^=1u<<at;
        u[i]+=distance;
        for(int j=1;j<len;j++){
            int col=stack[j],step=distance-entered[col];
            u[owner[col]]+=step;v[col]-=step;
        }
        while(at!=16){int last=prev[at];owner[at]=owner[last];at=last;}
    }
    for(int j=0;j<16;j++)if(owner[j])ans[owner[j]-1]=j;
    return true;
}
#endif
static void assign40(Cost &a,int rows,int cols,int *ans,bool fast){
#if defined(__x86_64__) && defined(__GNUC__)
    if(fast && cols==16 && rows>1 && __builtin_cpu_supports("avx2") && solve16_40(a,rows,ans))return;
#endif
    solve(a,rows,cols,ans,true);
}
